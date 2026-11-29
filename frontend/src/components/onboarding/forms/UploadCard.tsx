"use client";

import {
  DEFAULT_MAX_UPLOAD_BANKS,
  DEFAULT_MAX_UPLOAD_FILES,
  MultiBankUploader,
} from "@/components/ledger/MultiBankUploader";
import {
  ACTIVE_CARD_CLASS,
  FormCardHeader,
} from "@/components/onboarding/forms/FormCard";
import { api } from "@/lib/api";
import type { BankCountry, OnboardingView } from "@/lib/onboardingTypes";

type Props = {
  bankOptions: string[];
  countries?: BankCountry[];
  maxBanks?: number;
  maxFiles?: number;
  onView: (view: OnboardingView) => void;
  onCancel?: () => void;
};

export function UploadCard({
  bankOptions,
  countries,
  maxBanks = DEFAULT_MAX_UPLOAD_BANKS,
  maxFiles = DEFAULT_MAX_UPLOAD_FILES,
  onView,
  onCancel,
}: Props) {
  return (
    <div className={ACTIVE_CARD_CLASS}>
      <FormCardHeader
        icon="file"
        title="Sube tus estados de cuenta"
        subtitle={`Una fila por banco. Hasta ${maxFiles} PDF de hasta ${maxBanks} bancos en una subida.`}
      />
      <MultiBankUploader
        initialBanks={bankOptions.slice(0, maxBanks)}
        knownBanks={bankOptions}
        countries={countries}
        maxBanks={maxBanks}
        maxFiles={maxFiles}
        submitLabel="Subir PDF"
        onSubmit={async (rows) => onView(await api.uploadStatements(rows))}
        onCancel={onCancel}
        cancelLabel="Volver a los bancos"
      />
    </div>
  );
}
