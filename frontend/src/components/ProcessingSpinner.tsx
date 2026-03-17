import { useTranslation } from 'react-i18next';

export function ProcessingSpinner() {
  const { t } = useTranslation();
  return (
    <div className="processing-spinner-container">
      <div className="spinner" />
      <p className="spinner-text">{t('processing.processingVideo')}</p>
      <p className="spinner-subtext">{t('processing.mayTakeAMoment')}</p>
    </div>
  );
}
