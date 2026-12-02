import React from 'react';

interface NeertrixLogoProps {
  size?: 'sm' | 'md' | 'lg';
}

export const NeertrixLogo: React.FC<NeertrixLogoProps> = ({ size = 'sm' }) => {
  const dim = size === 'lg' ? 'w-12 h-12' : size === 'md' ? 'w-10 h-10' : 'w-9 h-9';
  return (
    <div className={`${dim} shrink-0 flex items-center justify-center`} aria-hidden="true">
      <svg viewBox="0 0 40 40" className="w-full h-full" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="40" height="40" rx="10" fill="#1E4D7B" />
        {/* Precision water droplet silhouette */}
        <path
          d="M20 6.5C20 6.5 11.2 16.4 11.2 23.1C11.2 28.2 15.1 32.5 20 32.5C24.9 32.5 28.8 28.2 28.8 23.1C28.8 16.4 20 6.5 20 6.5Z"
          fill="#0F8A9C"
          stroke="#FFFFFF"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        {/* Dynamic dual distribution wave inside droplet */}
        <path
          d="M12.6 22.8C14.7 21.1 17.2 21.1 19.6 22.7C22 24.3 24.6 24.4 27.3 22.6"
          stroke="#FFFFFF"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <path
          d="M13.8 26.8C15.8 25.5 17.9 25.5 20 26.8C22.1 28.1 24.2 28.1 26.2 26.7"
          stroke="#BAE6FD"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        {/* Smart telemetry node highlight */}
        <circle cx="20" cy="14.6" r="1.9" fill="#FFFFFF" />
      </svg>
    </div>
  );
};
