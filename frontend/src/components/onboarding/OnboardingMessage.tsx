import { Bubble } from "@/components/inbox/ThreadEntries";
import type {
  OnboardingMessage as Message,
  OnboardingView,
} from "@/lib/onboardingTypes";

type Props = {
  message: Message;
  onView: (view: OnboardingView) => void;
};

function AgentText({ text }: { text: string }) {
  return (
    <Bubble align="start">
      <span className="text-muted text-xs">Agente Belo</span>
      <p className="whitespace-pre-wrap text-sm">{text}</p>
    </Bubble>
  );
}

export function OnboardingMessage({ message }: Props) {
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
  return message.text ? <AgentText text={message.text} /> : null;
}
