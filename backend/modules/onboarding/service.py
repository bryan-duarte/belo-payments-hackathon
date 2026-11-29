import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from functools import partial
from uuid import UUID, uuid4

from clients.realtime import RealtimeSubscription
from contracts.gmail import GmailConnectionStatus
from contracts.onboarding import (
    BankSelectAnswer,
    BankSelectForm,
    FormAnswer,
    FormSpec,
    GmailConnectAnswer,
    OnboardingBank,
    OnboardingMessage,
    OnboardingStatus,
    OnboardingStep,
    OnboardingUpload,
    OnboardingView,
    PasswordAnswer,
    PasswordForm,
    RetryAnswer,
    RetryForm,
    UploadForm,
    WhatsAppAnswer,
)
from core.logging_config import get_logger
from modules.onboarding import templates
from modules.onboarding.dependencies import OnboardingDependencies
from modules.onboarding.errors import FormNotOpenError, OnboardingStepError, UnofferedBankError
from modules.onboarding.steps import StepContext, StepHandlers, onboarding_channel

logger = get_logger(__name__)

UPLOAD_FORM_KINDS = frozenset({"bank_select", "upload"})


class OnboardingService:
    def __init__(self, deps: OnboardingDependencies) -> None:
        self._deps = deps
        self._repository = deps.repository
        self._steps = StepHandlers()

    async def start(self, owner_id: UUID) -> OnboardingView:
        if await self._repository.create_session(owner_id):
            ctx = await self._context(owner_id)
            await ctx.enter(await self._steps.welcome(ctx))
            logger.info("onboarding_started", owner_id=str(owner_id))
        return await self.view(owner_id)

    async def view(self, owner_id: UUID) -> OnboardingView:
        session = await self._repository.get_session(owner_id)
        if session is None:
            return OnboardingView(
                step=OnboardingStep.WELCOME, status=OnboardingStatus.IN_PROGRESS, messages=[]
            )
        return OnboardingView(
            step=session.step,
            status=session.status,
            messages=await self._repository.messages(owner_id),
        )

    async def answer(self, owner_id: UUID, form_id: UUID, answer: FormAnswer) -> OnboardingView:
        message = await self._repository.form(owner_id, form_id)
        if message is None or message.answered or message.form is None:
            raise FormNotOpenError(str(form_id))
        if message.form.kind != answer.kind:
            raise OnboardingStepError(f"form {message.form.kind} got a {answer.kind} answer")
        await self._check(owner_id, answer)
        if not await self._repository.mark_answered(owner_id, form_id):
            raise FormNotOpenError(str(form_id))
        await self._apply(await self._context(owner_id), message.form, answer)
        return await self.view(owner_id)

    async def upload(
        self, owner_id: UUID, bank_name: str, files: list[OnboardingUpload]
    ) -> OnboardingView:
        if not files:
            raise OnboardingStepError("no file to upload")
        open_form = await self._repository.open_form(owner_id)
        if open_form is None or open_form.form is None or open_form.form_id is None:
            raise FormNotOpenError("no open form")
        if open_form.form.kind not in UPLOAD_FORM_KINDS:
            raise OnboardingStepError(f"form {open_form.form.kind} takes no upload")
        self._require_offered_bank(open_form.form, bank_name)
        [profile] = await self._deps.statements.ensure_banks(owner_id, [bank_name])
        if not await self._repository.mark_answered(owner_id, open_form.form_id):
            raise FormNotOpenError(str(open_form.form_id))
        ctx = await self._context(owner_id)
        bank = OnboardingBank(slug=profile.slug, display_name=profile.display_name)
        other_banks = [known for known in ctx.session.banks if known.slug != bank.slug]
        await ctx.save_banks([*other_banks, bank])
        await ctx.echo(templates.upload_echo(bank.display_name, len(files)))
        await self._spawn(
            ctx, OnboardingStep.DISCOVER, partial(self._steps.uploaded, ctx, bank, files)
        )
        return await self.view(owner_id)

    async def retry(self, owner_id: UUID) -> OnboardingView:
        open_form = await self._repository.open_form(owner_id)
        if open_form is None or not isinstance(open_form.form, RetryForm):
            raise FormNotOpenError("no retry form is open")
        assert open_form.form_id is not None
        return await self.answer(owner_id, open_form.form_id, RetryAnswer(kind="retry"))

    async def follow(
        self, owner_id: UUID, since_seq: int, keep_alive_s: float
    ) -> AsyncIterator[OnboardingMessage | None]:
        """Stored messages after `since_seq`, then live ones. None means a quiet keep-alive."""
        subscription = self._deps.realtime.subscribe(onboarding_channel(owner_id))
        try:
            stored = await self._repository.messages(owner_id, since_seq)
        except Exception:
            await subscription.aclose()
            raise
        return _replay_then_follow(stored, since_seq, subscription, keep_alive_s)

    async def sweep_interrupted(self) -> int:
        """A restart kills the background steps. Offer a retry on each stalled session."""
        stalled_owner_ids = await self._repository.stalled_owners()
        for owner_id in stalled_owner_ids:
            await self._ask_retry(await self._context(owner_id))
        if stalled_owner_ids:
            logger.warning("onboarding_sessions_swept", count=len(stalled_owner_ids))
        return len(stalled_owner_ids)

    def _require_offered_bank(self, form: FormSpec, bank_name: str) -> None:
        bank_slug = self._deps.statements.bank_slug(bank_name)
        offered_slugs = {self._deps.statements.bank_slug(name) for name in _bank_options(form)}
        accepts_any_bank = isinstance(form, BankSelectForm) and form.allow_other
        is_offered_bank = accepts_any_bank or bank_slug in offered_slugs
        if not bank_slug or not is_offered_bank:
            raise UnofferedBankError(bank_name)

    async def _check(self, owner_id: UUID, answer: FormAnswer) -> None:
        """Checks that keep the form open when they fail."""
        match answer:
            case GmailConnectAnswer(connected=True):
                state = await self._deps.gmail.status(owner_id)
                if state.status is not GmailConnectionStatus.ACTIVE:
                    raise OnboardingStepError("gmail is not connected yet")
            case PasswordAnswer(skip=False, password=None):
                raise OnboardingStepError("a password or a skip is required")
            case WhatsAppAnswer(skip=False, phone=None):
                raise OnboardingStepError("a phone or a skip is required")
            case WhatsAppAnswer(skip=False, phone=str() as phone):
                await self._deps.whatsapp.register(owner_id, phone)

    async def _apply(self, ctx: StepContext, form: FormSpec, answer: FormAnswer) -> None:
        match answer:
            case GmailConnectAnswer(connected=connected):
                await ctx.echo(templates.GMAIL_ECHO if connected else templates.NOT_NOW_ECHO)
                await ctx.enter(await self._steps.gmail_answered(ctx, connected))
            case BankSelectAnswer(banks=names):
                await ctx.echo(templates.banks_echo(names))
                next_step = await self._steps.banks_chosen(ctx, names)
                if next_step is OnboardingStep.DISCOVER:
                    await self._spawn(ctx, next_step, partial(self._steps.discover, ctx))
                else:
                    await ctx.enter(next_step)
            case PasswordAnswer(skip=True):
                assert isinstance(form, PasswordForm)
                await ctx.echo(templates.skip_echo(form.bank_name))
                await self._spawn(
                    ctx, OnboardingStep.PASSWORDS, partial(self._steps.password_skipped, ctx, form)
                )
            case PasswordAnswer(password=password) if password is not None:
                assert isinstance(form, PasswordForm)
                await ctx.echo(templates.password_echo(form.bank_name))
                await self._spawn(
                    ctx,
                    OnboardingStep.PASSWORDS,
                    partial(self._steps.password_given, ctx, form, password),
                )
            case WhatsAppAnswer(skip=skip, phone=phone):
                is_phone_saved = not skip and phone is not None
                await ctx.echo(
                    templates.phone_echo(phone) if is_phone_saved else templates.NOT_NOW_ECHO
                )
                await ctx.enter(await self._steps.finish(ctx))
            case RetryAnswer():
                await ctx.echo(templates.RETRY_ECHO)
                await self._spawn(ctx, ctx.session.step, partial(self._steps.resume, ctx))

    async def _spawn(
        self,
        ctx: StepContext,
        step: OnboardingStep,
        work: Callable[[], Awaitable[OnboardingStep]],
    ) -> None:
        await ctx.enter(step)
        self._deps.registry.spawn(uuid4(), self._run_long(ctx, work), owner_id=ctx.owner_id)

    async def _run_long(
        self, ctx: StepContext, work: Callable[[], Awaitable[OnboardingStep]]
    ) -> None:
        try:
            await ctx.enter(await work())
        except Exception:
            logger.exception(
                "onboarding_step_failed", owner_id=str(ctx.owner_id), step=ctx.session.step.value
            )
            await self._ask_retry(ctx)

    async def _ask_retry(self, ctx: StepContext) -> None:
        await ctx.ask(RetryForm(), text=templates.STOPPED_TEXT)

    async def _context(self, owner_id: UUID) -> StepContext:
        session = await self._repository.get_session(owner_id)
        if session is None:
            raise OnboardingStepError("onboarding has not started")
        return StepContext(self._deps, session)


def _bank_options(form: FormSpec) -> list[str]:
    match form:
        case UploadForm(bank_options=bank_options):
            return bank_options
        case BankSelectForm(options=bank_options):
            return bank_options
    return []


async def _replay_then_follow(
    stored: list[OnboardingMessage],
    since_seq: int,
    subscription: RealtimeSubscription,
    keep_alive_s: float,
) -> AsyncIterator[OnboardingMessage | None]:
    last_seq = since_seq
    try:
        for message in stored:
            yield message
            last_seq = message.seq
        while True:
            try:
                event = await asyncio.wait_for(anext(subscription), keep_alive_s)
            except TimeoutError:
                yield None
                continue
            message = OnboardingMessage.model_validate(event.payload)
            if message.seq <= last_seq:
                continue
            yield message
            last_seq = message.seq
    finally:
        await subscription.aclose()
