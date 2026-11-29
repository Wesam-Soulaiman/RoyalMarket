import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import ar from '@/locales/ar.json';
import en from '@/locales/en.json';

const savedLanguage = localStorage.getItem('royalmarket-customer-language');
const language = savedLanguage === 'en' ? 'en' : 'ar';

void i18n.use(initReactI18next).init({
  resources: { ar: { translation: ar }, en: { translation: en } },
  lng: language,
  fallbackLng: 'ar',
  supportedLngs: ['ar', 'en'],
  interpolation: { escapeValue: false },
  react: { useSuspense: false },
});

export default i18n;
