'use client';

import React from 'react';

interface MainContentProps {
  children: React.ReactNode;
}

const MainContent: React.FC<MainContentProps> = ({ children }) => {
  return (
    <main className="flex-1 w-full overflow-hidden">
      <div className="px-8 py-4">
        {children}
      </div>
    </main>
  );
};

export default MainContent;
