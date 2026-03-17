import { useState, useRef, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import type { ProcessingResult } from '../api';
import { processVideo } from '../api';

interface UploadTabProps {
  onProcessingStart: () => void;
  onProcessingComplete: (result: ProcessingResult) => void;
  onProcessingError: (message: string) => void;
}

export function UploadTab({
  onProcessingStart,
  onProcessingComplete,
  onProcessingError,
}: UploadTabProps) {
  const { t } = useTranslation();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFile = useCallback((file: File) => {
    const validTypes = ['video/mp4', 'video/quicktime', 'video/webm'];
    if (!validTypes.includes(file.type)) {
      onProcessingError(t('upload.invalidFileType'));
      return;
    }
    setSelectedFile(file);
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
  }, [onProcessingError, t]);

  const handleFileChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFile(file);
    }
  }, [handleFile]);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) {
      handleFile(file);
    }
  }, [handleFile]);

  const handleClear = useCallback(() => {
    setSelectedFile(null);
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setPreviewUrl(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }, [previewUrl]);

  const handleProcess = useCallback(async () => {
    if (!selectedFile) return;
    onProcessingStart();
    try {
      const result = await processVideo(selectedFile);
      if (result.success) {
        onProcessingComplete(result);
      } else {
        onProcessingError(result.error || t('upload.processingFailed'));
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : t('upload.unexpectedError');
      onProcessingError(message);
    }
  }, [selectedFile, onProcessingStart, onProcessingComplete, onProcessingError, t]);

  return (
    <div className="upload-tab">
      <div
        className={`upload-zone ${isDragOver ? 'upload-zone-active' : ''} ${selectedFile ? 'upload-zone-has-file' : ''}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            fileInputRef.current?.click();
          }
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm"
          onChange={handleFileChange}
          className="file-input-hidden"
        />
        {!selectedFile ? (
          <div className="upload-placeholder">
            <div className="upload-icon">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" y1="3" x2="12" y2="15" />
              </svg>
            </div>
            <p className="upload-text">{t('upload.dragAndDrop')}</p>
            <p className="upload-subtext">{t('upload.orClickToBrowse')}</p>
            <p className="upload-formats">{t('upload.supportedFormats')}</p>
          </div>
        ) : (
          <div className="upload-selected" onClick={(e) => e.stopPropagation()}>
            <p className="selected-file-name">{selectedFile.name}</p>
            <p className="selected-file-size">
              {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
            </p>
          </div>
        )}
      </div>

      {previewUrl && (
        <div className="video-preview-container">
          <video
            className="video-preview"
            src={previewUrl}
            controls
            muted
          />
        </div>
      )}

      <div className="upload-actions">
        <button
          className="btn-primary"
          onClick={handleProcess}
          disabled={!selectedFile}
          type="button"
        >
          {t('upload.processVideo')}
        </button>
        {selectedFile && (
          <button
            className="btn-secondary"
            onClick={handleClear}
            type="button"
          >
            {t('upload.clear')}
          </button>
        )}
      </div>
    </div>
  );
}
