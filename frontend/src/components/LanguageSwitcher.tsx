import { useTranslation } from 'react-i18next';

export function LanguageSwitcher() {
  const { i18n } = useTranslation();

  const toggleLanguage = () => {
    const next = i18n.language.startsWith('es') ? 'en' : 'es';
    i18n.changeLanguage(next);
  };

  return (
    <button
      className="language-switcher"
      onClick={toggleLanguage}
      type="button"
      title={i18n.language.startsWith('es') ? 'Switch to English' : 'Cambiar a Español'}
    >
      {i18n.language.startsWith('es') ? 'EN' : 'ES'}
    </button>
  );
}
