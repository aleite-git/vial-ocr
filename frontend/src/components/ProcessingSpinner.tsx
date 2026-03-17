export function ProcessingSpinner() {
  return (
    <div className="processing-spinner-container">
      <div className="spinner" />
      <p className="spinner-text">Processing video...</p>
      <p className="spinner-subtext">This may take a moment</p>
    </div>
  );
}
