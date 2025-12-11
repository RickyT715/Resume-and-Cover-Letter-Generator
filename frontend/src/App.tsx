import { useState } from 'react';
import { TaskSidebar } from './components/TaskSidebar';
import { TaskPanel } from './components/TaskPanel';
import { SettingsPanel } from './components/SettingsPanel';
import { PromptsPanel } from './components/PromptsPanel';
import { useWebSocket } from './hooks/useWebSocket';
import { Wifi, WifiOff, Settings, FileText } from 'lucide-react';

function App() {
  const { isConnected } = useWebSocket();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [promptsOpen, setPromptsOpen] = useState(false);

  return (
    <div className="flex h-screen bg-gray-100">
      {/* Left Sidebar - Task List */}
      <TaskSidebar />

      {/* Main Panel - Task Details */}
      <div className="flex-1 flex flex-col">
        {/* Top bar with connection status and buttons */}
        <div className="flex items-center justify-between px-4 py-2 bg-white border-b shadow-sm">
          {/* Connection status */}
          <div
            className={`text-xs flex items-center gap-1 px-2 py-1 rounded ${
              isConnected
                ? 'bg-green-100 text-green-700'
                : 'bg-red-100 text-red-700'
            }`}
          >
            {isConnected ? (
              <>
                <Wifi className="w-3 h-3" />
                Connected
              </>
            ) : (
              <>
                <WifiOff className="w-3 h-3" />
                Disconnected - Reconnecting...
              </>
            )}
          </div>

          {/* Action buttons */}
          <div className="flex items-center gap-3">
            <button
              onClick={() => setPromptsOpen(true)}
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-blue-600 bg-blue-50 hover:bg-blue-100 border border-blue-200 rounded-lg transition-colors"
              title="Edit Prompts"
            >
              <FileText className="w-4 h-4" />
              Prompts
            </button>
            <button
              onClick={() => setSettingsOpen(true)}
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 border border-gray-300 rounded-lg transition-colors"
              title="Settings"
            >
              <Settings className="w-4 h-4" />
              Settings
            </button>
          </div>
        </div>

        <TaskPanel />
      </div>

      {/* Settings Modal */}
      <SettingsPanel 
        isOpen={settingsOpen} 
        onClose={() => setSettingsOpen(false)} 
      />

      {/* Prompts Modal */}
      <PromptsPanel 
        isOpen={promptsOpen} 
        onClose={() => setPromptsOpen(false)} 
      />
    </div>
  );
}

export default App;
