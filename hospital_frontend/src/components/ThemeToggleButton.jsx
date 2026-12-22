import React from 'react';
import { Moon, Sun } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';

export function ThemeToggleButton({ showLabel = true }) {
  const { theme, toggleTheme } = useTheme();
  const isLight = theme === 'light';

  return (
    <button
      type="button"
      className="btn btn-outline btn-sm"
      onClick={toggleTheme}
      aria-label={isLight ? 'Switch to dark mode' : 'Switch to light mode'}
      title={isLight ? 'Switch to Dark Mode' : 'Switch to Light Mode'}
    >
      {isLight ? <Moon size={16} /> : <Sun size={16} />}
      {showLabel ? <span className="hide-xs">{isLight ? 'Dark Mode' : 'Light Mode'}</span> : null}
    </button>
  );
}
