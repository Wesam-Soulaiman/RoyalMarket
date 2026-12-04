import i18n from 'i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
import HttpBackend from 'i18next-http-backend';
import { initReactI18next } from 'react-i18next';

void i18n
  .use(HttpBackend)
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    supportedLngs: ['ar', 'en'],
    fallbackLng: 'ar',
    defaultNS: 'common',
    ns: [
      'common',
      'auth',
      'catalog',
      'brands',
      'products',
      'inventory',
      'stockCounts',
      'suppliers',
      'purchases',
      'orders',
      'delivery',
      'employees',
      'roles',
      'audit',
      'dashboard',
      'promotions',
      'banners',
      'pos',
    ],
    load: 'languageOnly',
    interpolation: { escapeValue: false },
    detection: {
      order: ['localStorage', 'htmlTag', 'navigator'],
      caches: ['localStorage'],
      lookupLocalStorage: 'royalmarket-language',
    },
    backend: {
      loadPath: '/locales/{{lng}}/{{ns}}.json',
    },
    react: { useSuspense: true },
  });

export default i18n;
