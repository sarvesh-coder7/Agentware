import React from 'react';

export const Footer: React.FC = () => {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <p className="footer-copy">
          &copy; {new Date().getFullYear()} Zyro — AI Developer Workflow Platform.
        </p>
      </div>
    </footer>
  );
};
