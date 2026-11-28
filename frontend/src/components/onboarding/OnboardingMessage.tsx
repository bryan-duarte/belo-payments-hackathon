import { Bubble } from "@/components/inbox/ThreadEntries";
import { BankSelectCard } from "@/components/onboarding/forms/BankSelectCard";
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

function AgentText({ text }: { text: string }) {
  return (
    <Bubble align="start">
      <span className="text-muted text-xs">Agente Belo</span>
      <p className="whitespace-pre-wrap text-sm">{text}</p>
    </Bubble>
  );
}

function ClosedForm({ form, tag }: { form: FormSpec; tag: string }) {
  const title =
    form.kind === "password"
      ? `${FORM_TITLES.password} de ${form.bank_name}`
      : FORM_TITLES[form.kind];
  return (
    <p className="flex items-center gap-2 text-muted text-xs">
      <span className="rounded-full bg-sunken px-2 py-0.5 text-ink">{tag}</span>
      {title}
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
          formId={formId}
          bankOptions={form.bank_options}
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
      <Bubble align="end">
        <span className="text-muted text-xs">Tú</span>
        <p className="whitespace-pre-wrap text-sm">{message.text}</p>
      </Bubble>
    );
  }
  if (message.kind === "progress") {
    return (
      <p className="flex items-center gap-3 text-sm">
        <span aria-hidden className="size-2 shrink-0 rounded-full bg-ink" />
        {message.text}
      </p>
    );
  }
  const agentText = message.text ? <AgentText text={message.text} /> : null;
  if (message.kind === "summary" && message.data) {
    return (
      <div className="flex flex-col gap-3">
        {agentText}
        <SummaryCard data={message.data} />
      </div>
    );
  }
  if (message.kind === "form" && message.form && message.form_id) {
    return (
      <div className="flex flex-col gap-3">
        {agentText}
        {!isActiveForm ? (
          <ClosedForm
            form={message.form}
            tag={message.answered ? "Respondido" : "Cerrado"}
          />
        ) : (
          <OpenForm
            formId={message.form_id}
            form={message.form}
            onView={onView}
          />
        )}
      </div>
    );
  }
  return agentText;
}
