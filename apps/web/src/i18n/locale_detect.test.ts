import { describe, expect, it } from "vitest";
import { detectLocale } from "./locale_detect";

describe("i18n locale_detect", () => {
  it("follows cookie -> account -> Accept-Language -> default precedence", () => {
    expect(
      detectLocale({
        cookieLocale: "en-US",
        accountLocale: "th",
        acceptLanguage: "th-TH,th;q=0.9",
      }),
    ).toBe("en");

    expect(
      detectLocale({
        cookieLocale: "fr-FR",
        accountLocale: "en_GB",
        acceptLanguage: "th-TH,th;q=0.9",
      }),
    ).toBe("en");

    expect(
      detectLocale({
        cookieLocale: null,
        accountLocale: null,
        acceptLanguage: "ja;q=0.9, en-US;q=0.8, th;q=0.5",
      }),
    ).toBe("en");

    expect(
      detectLocale({
        cookieLocale: null,
        accountLocale: null,
        acceptLanguage: "fr-FR,de;q=0.8",
      }),
    ).toBe("th");
  });
});
