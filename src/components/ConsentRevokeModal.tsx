
import React from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { AlertTriangle, Shield } from 'lucide-react';

interface ConsentEntry {
  id: string;
  appName: string;
  dataShared: string[];
  sharedOn: string;
  expiry: string;
  status: 'active' | 'revoked';
  blockchainTx: string;
}

interface ConsentRevokeModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  consent: ConsentEntry | null;
  darkMode: boolean;
}

const ConsentRevokeModal: React.FC<ConsentRevokeModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  consent,
  darkMode
}) => {
  if (!consent) return null;

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className={`sm:max-w-md ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white'
      }`}>
        <DialogHeader>
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-12 h-12 bg-gradient-to-br from-[#EF4444] to-[#F97316] rounded-lg flex items-center justify-center">
              <AlertTriangle className="w-6 h-6 text-white" />
            </div>
            <div>
              <DialogTitle className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
                Revoke Consent
              </DialogTitle>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
                This action cannot be undone
              </p>
            </div>
          </div>
        </DialogHeader>

        <div className={`p-4 rounded-lg border ${
          darkMode ? 'bg-gray-700 border-gray-600' : 'bg-red-50 border-red-200'
        }`}>
          <div className="flex items-start space-x-3">
            <Shield className="w-5 h-5 text-[#EF4444] mt-0.5" />
            <div className="flex-1">
              <h3 className={`font-medium mb-2 ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
                {consent.appName}
              </h3>
              <p className={`text-sm mb-3 ${darkMode ? 'text-gray-300' : 'text-[#374151]'}`}>
                You are about to revoke consent for data sharing with this application. 
                This will immediately stop all data access and create an immutable blockchain record.
              </p>
              
              <div className="space-y-2">
                <h4 className={`text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Data to be protected:
                </h4>
                <div className="flex flex-wrap gap-1">
                  {consent.dataShared.map((data, idx) => (
                    <span 
                      key={idx}
                      className={`text-xs px-2 py-1 rounded-full ${
                        darkMode ? 'bg-gray-600 text-gray-300' : 'bg-white text-gray-700'
                      }`}
                    >
                      {data}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>

        <DialogFooter className="flex justify-end space-x-2">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button 
            onClick={onConfirm}
            className="bg-[#EF4444] hover:bg-[#DC2626] text-white"
          >
            Yes, Revoke Consent
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default ConsentRevokeModal;
