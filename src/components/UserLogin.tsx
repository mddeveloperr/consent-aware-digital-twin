import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { User, Wifi } from 'lucide-react';

interface UserLoginProps {
  user: { name: string } | null;
  onLogin: (user: { name: string }) => void;
  onLogout: () => void;
}

const UserLogin: React.FC<UserLoginProps> = ({ user, onLogin, onLogout }) => {
  const [username, setUsername] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    
    if (!username.trim()) {
      setError('Username is required.');
      return;
    }
    
    // Simple username-based login for Digital Twin
    onLogin({ name: username.trim() });
    setUsername('');
  };

  if (user) {
    return (
      <div className="flex justify-between items-center mb-6 p-4 bg-gradient-to-r from-green-50 to-blue-50 rounded-lg border border-green-200">
        <div className="flex items-center">
          <div className="w-10 h-10 bg-gradient-to-br from-green-500 to-blue-600 rounded-full flex items-center justify-center mr-3">
            <User className="w-5 h-5 text-white" />
          </div>
          <div>
            <span className="text-gray-800 text-base font-semibold">Welcome, {user.name}</span>
            <div className="flex items-center text-sm text-green-600">
              <Wifi className="w-4 h-4 mr-1" />
              <span>Real-time updates active</span>
            </div>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={onLogout} className="bg-white hover:bg-gray-50">
          Logout
        </Button>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8 min-h-[80vh] flex items-center justify-center">
      <div className="w-full flex flex-col md:flex-row items-center justify-center rounded-3xl shadow-2xl bg-white/70 overflow-hidden border border-gray-100">
        {/* Left: Form */}
        <div className="w-full md:w-1/2 flex flex-col items-center justify-center px-8 py-12">
          <div className="w-full max-w-sm">
            <h1 className="text-3xl font-extrabold text-gray-900 mb-2 tracking-tight">Consent-Aware Digital Twin</h1>
            <p className="text-base text-gray-500 mb-8">Welcome! Enter your username to access your digital twin dashboard with real-time updates.</p>
            <div className="bg-white/95 shadow-lg rounded-xl px-8 py-8 border border-gray-100">
              <form onSubmit={handleSubmit} className="flex flex-col gap-4">
                <div className="mb-2">
                  <h2 className="text-xl font-bold text-gray-800 mb-4">Quick Login</h2>
                  <p className="text-sm text-gray-600 mb-4">No password required - just enter any username to start testing</p>
                </div>
                <div>
                  <label htmlFor="username" className="block text-xs font-semibold text-gray-600 mb-1">Username</label>
                  <input
                    className="border border-gray-300 rounded-lg px-3 py-2 w-full focus:outline-none focus:ring-2 focus:ring-blue-200 text-sm"
                    type="text"
                    name="username"
                    id="username"
                    placeholder="Enter any username (e.g., john_doe, test_user)"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    autoComplete="username"
                  />
                  <p className="text-xs text-gray-500 mt-1">Try: admin_test, demo_user, or your_name</p>
                </div>
                {error && <span className="text-xs text-red-500 mt-1">{error}</span>}
                <Button
                  type="submit"
                  variant="default"
                  size="lg"
                  className="mt-2 w-full bg-blue-900 hover:bg-blue-800 text-white font-semibold rounded-lg py-2 text-base shadow"
                >
                  Connect to Digital Twin
                </Button>
                <div className="mt-4 p-3 bg-blue-50 rounded-lg border border-blue-200">
                  <p className="text-xs text-blue-800">
                    <Wifi className="w-4 h-4 inline mr-1" />
                    Your login will automatically connect to real-time WebSocket updates
                  </p>
                </div>
              </form>
            </div>
          </div>
        </div>
        {/* Right: 3D Image */}
        <div className="w-full md:w-1/2 flex items-center justify-center px-8 py-12 bg-gradient-to-tl from-[#e0e7ef] to-[#f8fafc] h-full">
          <img
            src="/image.png"
            alt="3D Digital Twin Illustration"
            className="w-full max-w-md drop-shadow-2xl rounded-2xl"
            style={{ objectFit: 'contain' }}
          />
        </div>
      </div>
    </div>
  );
};

export default UserLogin;
