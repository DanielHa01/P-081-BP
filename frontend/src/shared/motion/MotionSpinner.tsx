// Movie Booking · src/components/shared/LoadingIcon.jsx
export function MotionSpinner() {
  return (
    <svg className="movie-spinner" width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle opacity=".25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path opacity=".75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
    </svg>
  );
}
