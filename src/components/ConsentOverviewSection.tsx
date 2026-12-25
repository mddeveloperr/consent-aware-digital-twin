import React, { useEffect, useState } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';

interface Consent {
  id: string;
  data_type: string;
  shared_with: string;
  purpose: string;
  status: string;
  timestamp: string;
  decision?: string;
}

interface ConsentOverviewSectionProps {
  userId: string;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5002';

const ConsentOverviewSection: React.FC<ConsentOverviewSectionProps> = ({ userId }) => {
  const [consents, setConsents] = useState<Consent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchConsents();
  }, [userId]);

  const fetchConsents = async () => {
    setLoading(true);
    setError(null);
    try {
  const response = await fetch(`${API_BASE_URL}/api/consent/user/${userId}`);
      if (!response.ok) throw new Error('Failed to fetch consents');
      const data = await response.json();
      setConsents(data.consents || []);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleAction = async (consentId: string, action: 'approve' | 'reject' | 'revoke') => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/consents/${userId}/${consentId}/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action })
      });
      if (!response.ok) throw new Error('Failed to update consent');
      await fetchConsents();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <Card className="mb-6 p-4">
      <h2 className="text-xl font-bold mb-4">Consent Overview & Actions</h2>
      {loading ? <div>Loading...</div> : null}
      {error ? <div className="text-red-500">{error}</div> : null}
      <table className="w-full border">
        <thead>
          <tr>
            <th>Type</th>
            <th>Shared With</th>
            <th>Purpose</th>
            <th>Status</th>
            <th>Timestamp</th>
            <th>Decision</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {consents.map(consent => (
            <tr key={consent.id}>
              <td>{consent.data_type}</td>
              <td>{consent.shared_with}</td>
              <td>{consent.purpose}</td>
              <td>{consent.status}</td>
              <td>{consent.timestamp}</td>
              <td>{consent.decision || '-'}</td>
              <td>
                {consent.status === 'pending' && (
                  <>
                    <Button size="sm" onClick={() => handleAction(consent.id, 'approve')}>Approve</Button>
                    <Button size="sm" variant="destructive" onClick={() => handleAction(consent.id, 'reject')}>Reject</Button>
                  </>
                )}
                {consent.status === 'active' && (
                  <Button size="sm" variant="destructive" onClick={() => handleAction(consent.id, 'revoke')}>Revoke</Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
};

export default ConsentOverviewSection;
