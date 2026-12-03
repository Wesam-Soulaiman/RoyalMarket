export type POSLanguage = 'ar' | 'en';

export function tr(language: POSLanguage, ar: string, en: string): string {
  return language === 'ar' ? ar : en;
}
