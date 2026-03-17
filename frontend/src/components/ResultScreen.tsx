import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { ProcessingResult } from '../api';

interface ResultScreenProps {
  result: ProcessingResult;
  onScanAnother: () => void;
  onProcessAnother: () => void;
}

export function ResultScreen({
  result,
  onScanAnother,
  onProcessAnother,
}: ResultScreenProps) {
  const { t } = useTranslation();
  const [detailsOpen, setDetailsOpen] = useState(false);

  const confidenceClass = (): string => {
    switch (result.confidence_label) {
      case 'High':
        return 'confidence-high';
      case 'Medium':
        return 'confidence-medium';
      case 'Low':
        return 'confidence-low';
      default:
        return '';
    }
  };

  const confidenceLabel = (): string => {
    switch (result.confidence_label) {
      case 'High':
        return t('result.highConfidence');
      case 'Medium':
        return t('result.mediumConfidence');
      case 'Low':
        return t('result.lowConfidence');
      default:
        return '';
    }
  };

  return (
    <div className="result-screen">
      <div className="result-card">
        <h2 className="result-heading">{t('result.detectedNumber')}</h2>
        <p className="result-number">{result.display_number}</p>

        <div className="result-meta">
          <span className={`confidence-badge ${confidenceClass()}`}>
            {confidenceLabel()}
          </span>
          <span className="confidence-value">
            ({(result.confidence * 100).toFixed(1)}%)
          </span>
        </div>

        {result.review_recommended && (
          <div className="review-warning">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
              <line x1="12" y1="9" x2="12" y2="13" />
              <line x1="12" y1="17" x2="12.01" y2="17" />
            </svg>
            <span>{t('result.reviewWarning')}</span>
          </div>
        )}
      </div>

      <div className="result-actions">
        <button
          className="btn-primary"
          onClick={onScanAnother}
          type="button"
        >
          {t('result.scanAnother')}
        </button>
        <button
          className="btn-secondary"
          onClick={onProcessAnother}
          type="button"
        >
          {t('result.processAnother')}
        </button>
      </div>

      <div className="details-collapsible">
        <button
          className="details-toggle"
          onClick={() => setDetailsOpen(!detailsOpen)}
          type="button"
        >
          <span>{detailsOpen ? t('result.hideDetails') : t('result.showDetails')}</span>
          <svg
            className={`details-arrow ${detailsOpen ? 'details-arrow-open' : ''}`}
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </button>

        {detailsOpen && (
          <div className="details-content">
            {result.partials.length > 0 && (
              <div className="details-section">
                <h4>{t('result.partialReads')}</h4>
                <ul className="partials-list">
                  {result.partials.map((partial, index) => (
                    <li key={index} className="partial-item">
                      <span className="partial-text">{partial.text}</span>
                      <span className="partial-confidence">
                        {(partial.confidence * 100).toFixed(1)}%
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {result.candidates.length > 0 && (
              <div className="details-section">
                <h4>{t('result.candidateAlternatives')}</h4>
                <ul className="candidates-list">
                  {result.candidates.map((candidate, index) => (
                    <li key={index} className="partial-item">
                      <span className="partial-text">{candidate.text}</span>
                      <span className="partial-confidence">
                        {t('result.seen', {
                          count: candidate.count,
                          confidence: (candidate.avg_confidence * 100).toFixed(1),
                        })}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="details-section">
              <h4>{t('result.processingInfo')}</h4>
              <p>{t('result.partialReadsExtracted', { count: result.partials.length })}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
