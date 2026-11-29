import { KalendiumMark } from "@/components/brand/KalendiumMark";
import { BankSelectCard } from "@/components/onboarding/forms/BankSelectCard";
import { Icon, type IconName } from "@/components/onboarding/forms/FormCard";
import { GmailConnectCard } from "@/components/onboarding/forms/GmailConnectCard";
import { PasswordCard } from "@/components/onboarding/forms/PasswordCard";
import { RetryCard } from "@/components/onboarding/forms/RetryCard";
import { UploadCard } from "@/components/onboarding/forms/UploadCard";
import { WhatsAppCard } from "@/components/onboarding/forms/WhatsAppCard";
import { SummaryCard } from "@/components/onboarding/SummaryCard";
import type {
  FormSpec,
  OnboardingMessage as Message,
  OnboardingView,
} from "@/lib/onboardingTypes";

type OnView = (view: OnboardingView) => void;

type Props = {
  message: Message;
  isActiveForm: boolean;
  onView: OnView;
};

const FORM_TITLES: Record<FormSpec["kind"], string> = {
  gmail_connect: "Conectar Gmail",
  bank_select: "Elegir bancos",
  password: "Clave del estado de cuenta",
  upload: "Subir estados de cuenta",
  whatsapp_phone: "WhatsApp",
  retry: "Reintentar",
};

const FORM_ICONS: Record<FormSpec["kind"], IconName> = {
  gmail_connect: "mail",
  bank_select: "bank",
  password: "lock",
  upload: "file",
  whatsapp_phone: "phone",
  retry: "file",
};

/** Anything the agent attaches sits on the same left edge as its text. */
const AGENT_INDENT_CLASS = "sm:pl-10";

function AgentText({ text }: { text: string }) {
  return (
    <div className="flex items-start gap-3">
      <span
        aria-hidden
        className="flex size-7 shrink-0 items-center justify-center rounded-full bg-cloud"
      >
        <KalendiumMark className="size-3.5" />
      </span>
      <div className="flex min-w-0 flex-col gap-1 pt-0.5">
        <span className="text-smoke text-xs leading-5">Agente</span>
        <p className="max-w-[560px] whitespace-pre-wrap text-[15px] text-inkstone leading-[1.6]">
          {text}
        </p>
      </div>
    </div>
  );
}

function ClosedForm({
  form,
  isAnswered,
}: {
  form: FormSpec;
  isAnswered: boolean;
}) {
  const title =
    form.kind === "password"
      ? `${FORM_TITLES.password} de ${form.bank_name}`
      : FORM_TITLES[form.kind];
  return (
    <p className="flex min-h-12 items-center gap-3 rounded-xl bg-cloud px-4 py-2.5 text-graphite text-sm">
      <Icon name={FORM_ICONS[form.kind]} />
      <span className="min-w-0 flex-1">{title}</span>
      {isAnswered ? (
        <span className="inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full bg-inkstone px-2.5 text-white text-xs">
          <Icon name="check" className="size-3" />
          Respondido
        </span>
      ) : (
        <span className="inline-flex h-6 shrink-0 items-center rounded-full bg-porcelain px-2.5 text-slate text-xs">
          Cerrado
        </span>
      )}
    </p>
  );
}

function OpenForm({
  formId,
  form,
  onView,
}: {
  formId: string;
  form: FormSpec;
  onView: OnView;
}) {
  switch (form.kind) {
    case "gmail_connect":
      return <GmailConnectCard formId={formId} onView={onView} />;
    case "bank_select":
      return <BankSelectCard formId={formId} form={form} onView={onView} />;
    case "password":
      return <PasswordCard formId={formId} form={form} onView={onView} />;
    case "upload":
      return (
        <UploadCard
          bankOptions={form.bank_options}
          countries={form.countries}
          maxBanks={form.max_banks}
          maxFiles={form.max_files}
          onView={onView}
        />
      );
    case "whatsapp_phone":
      return <WhatsAppCard formId={formId} form={form} onView={onView} />;
    case "retry":
      return <RetryCard formId={formId} onView={onView} />;
  }
}

export function OnboardingMessage({ message, isActiveForm, onView }: Props) {
  if (message.role === "user") {
    return (
      <div className="flex max-w-[85%] flex-col items-end gap-1 self-end">
        <span className="text-smoke text-xs leading-5">Tú</span>
        <p className="max-w-[420px] whitespace-pre-wrap rounded-2xl rounded-br-md bg-cloud px-4 py-2.5 text-[15px] text-inkstone leading-[1.5]">
          {message.text}
        </p>
      </div>
    );
  }
  if (message.kind === "progress") {
    return (
      <p
        className={`${AGENT_INDENT_CLASS} flex items-center gap-2 text-[13px] text-slate`}
      >
        <Icon name="file" />
        {message.text}
      </p>
    );
  }
  const agentText = message.text ? <AgentText text={message.text} /> : null;
  if (message.kind === "summary" && message.data) {
    return (
      <div className="flex flex-col gap-4">
        {agentText}
        <div className={AGENT_INDENT_CLASS}>
          <SummaryCard data={message.data} />
        </div>
      </div>
    );
  }
  if (message.kind === "form" && message.form && message.form_id) {
    return (
      <div className="flex flex-col gap-4">
        {agentText}
        <div className={AGENT_INDENT_CLASS}>
          {!isActiveForm ? (
            <ClosedForm form={message.form} isAnswered={message.answered} />
          ) : (
            <OpenForm
              formId={message.form_id}
              form={message.form}
              onView={onView}
            />
          )}
        </div>
      </div>
    );
  }
  return agentText;
}
