import type { Locale } from "@/i18n/config";
import type messages from "@/messages/vi.json";

// Type-safe i18n: `t("unknown.key")` and missing ICU arguments fail `tsc --noEmit`.
declare module "next-intl" {
  interface AppConfig {
    Locale: Locale;
    Messages: typeof messages;
  }
}
