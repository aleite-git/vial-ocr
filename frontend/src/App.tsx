import { useState, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import type { ProcessingResult } from './api';
import { UploadTab } from './components/UploadTab';
import { CameraTab } from './components/CameraTab';
import { ContinuousScanTab } from './components/ContinuousScanTab';
import { ResultScreen } from './components/ResultScreen';
import { ProcessingSpinner } from './components/ProcessingSpinner';
import { LanguageSwitcher } from './components/LanguageSwitcher';

type Tab = 'upload' | 'camera' | 'continuous';

function Footer() {
  const { t } = useTranslation();
  return (
    <footer className="app-footer">
      {t('app.footer')}
    </footer>
  );
}

function App() {
  const { t } = useTranslation();
  const [activeTab, setActiveTab] = useState<Tab>('upload');
  const [isProcessing, setIsProcessing] = useState(false);
  const [result, setResult] = useState<ProcessingResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleProcessingStart = useCallback(() => {
    setIsProcessing(true);
    setError(null);
    setResult(null);
  }, []);

  const handleProcessingComplete = useCallback((data: ProcessingResult) => {
    setIsProcessing(false);
    setResult(data);
  }, []);

  const handleProcessingError = useCallback((message: string) => {
    setIsProcessing(false);
    setError(message);
  }, []);

  const handleReset = useCallback(() => {
    setResult(null);
    setError(null);
    setIsProcessing(false);
  }, []);

  const handleScanAnother = useCallback(() => {
    handleReset();
    setActiveTab('camera');
  }, [handleReset]);

  const handleProcessAnother = useCallback(() => {
    handleReset();
    setActiveTab('upload');
  }, [handleReset]);

  if (isProcessing) {
    return (
      <div className="app-container">
        <header className="app-header">
          <h1 className="app-title">{t('app.title')}</h1>
          <LanguageSwitcher />
        </header>
        <ProcessingSpinner />
        <Footer />
      </div>
    );
  }

  if (result) {
    return (
      <div className="app-container">
        <header className="app-header">
          <h1 className="app-title">{t('app.title')}</h1>
          <LanguageSwitcher />
        </header>
        <ResultScreen
          result={result}
          onScanAnother={handleScanAnother}
          onProcessAnother={handleProcessAnother}
        />
        <Footer />
      </div>
    );
  }

  return (
    <div className="app-container">
      <header className="app-header">
        <h1 className="app-title">{t('app.title')}</h1>
        <LanguageSwitcher />
      </header>

      {error && (
        <div className="error-banner">
          <span>{error}</span>
          <button
            className="error-dismiss"
            onClick={() => setError(null)}
            type="button"
          >
            {t('app.dismiss')}
          </button>
        </div>
      )}

      <div className="tabs">
        <button
          className={`tab-button ${activeTab === 'upload' ? 'tab-active' : ''}`}
          onClick={() => setActiveTab('upload')}
          type="button"
        >
          {t('app.tabUpload')}
        </button>
        <button
          className={`tab-button ${activeTab === 'camera' ? 'tab-active' : ''}`}
          onClick={() => setActiveTab('camera')}
          type="button"
        >
          {t('app.tabCamera')}
        </button>
        <button
          className={`tab-button ${activeTab === 'continuous' ? 'tab-active' : ''}`}
          onClick={() => setActiveTab('continuous')}
          type="button"
        >
          {t('continuous.tabLabel')}
        </button>
      </div>

      <div className="tab-content">
        {activeTab === 'upload' && (
          <UploadTab
            onProcessingStart={handleProcessingStart}
            onProcessingComplete={handleProcessingComplete}
            onProcessingError={handleProcessingError}
          />
        )}
        {activeTab === 'camera' && (
          <CameraTab
            onProcessingStart={handleProcessingStart}
            onProcessingComplete={handleProcessingComplete}
            onProcessingError={handleProcessingError}
          />
        )}
        {activeTab === 'continuous' && <ContinuousScanTab />}
      </div>

      <Footer />
    </div>
  );
}

export default App;
