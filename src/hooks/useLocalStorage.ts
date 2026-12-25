import { useState, useEffect } from 'react';

/**
 * Custom hook for localStorage with automatic JSON serialization/deserialization
 * and error handling
 */
export function useLocalStorage<T>(
  key: string,
  defaultValue: T
): [T, (value: T | ((prev: T) => T)) => void, () => void] {
  // Initialize state from localStorage or default value
  const [storedValue, setStoredValue] = useState<T>(() => {
    try {
      const item = window.localStorage.getItem(key);
      return item ? JSON.parse(item) : defaultValue;
    } catch (error) {
      console.warn(`Error reading localStorage key "${key}":`, error);
      return defaultValue;
    }
  });

  // Update localStorage when state changes
  const setValue = (value: T | ((prev: T) => T)) => {
    try {
      // Allow value to be a function for consistency with useState
      const valueToStore = value instanceof Function ? value(storedValue) : value;
      setStoredValue(valueToStore);
      
      // Save to localStorage
      window.localStorage.setItem(key, JSON.stringify(valueToStore));
    } catch (error) {
      console.warn(`Error setting localStorage key "${key}":`, error);
    }
  };

  // Remove from localStorage
  const removeValue = () => {
    try {
      window.localStorage.removeItem(key);
      setStoredValue(defaultValue);
    } catch (error) {
      console.warn(`Error removing localStorage key "${key}":`, error);
    }
  };

  return [storedValue, setValue, removeValue];
}

/**
 * Hook specifically for user authentication persistence
 */
export function useUserPersistence() {
  const [user, setUser, clearUser] = useLocalStorage<{ name: string } | null>(
    'digitaltwin_user',
    null
  );

  return {
    user,
    setUser,
    clearUser,
    isLoggedIn: user !== null
  };
}

/**
 * Hook for dark mode preference persistence
 */
export function useDarkModePersistence() {
  const [darkMode, setDarkMode] = useLocalStorage<boolean>(
    'digitaltwin_darkmode',
    false
  );

  return {
    darkMode,
    setDarkMode,
    toggleDarkMode: () => setDarkMode(prev => !prev)
  };
}
