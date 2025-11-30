import { TaskSidebar } from './components/TaskSidebar';
import { TaskPanel } from './components/TaskPanel';
import { useWebSocket } from './hooks/useWebSocket';
import { Wifi, WifiOff } from 'lucide-react';

function App() {
  const { isConnected } = useWebSocket();

  return (
    <div className="flex h-screen bg-gray-100">
      {/* Left Sidebar - Task List */}
      <TaskSidebar />

      {/* Main Panel - Task Details */}
      <div className="flex-1 flex flex-col">
        {/* Connection status bar */}
        <div
          className={`px-4 py-1 text-xs flex items-center gap-1 ${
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

        <TaskPanel />
      </div>
    </div>
  );
}

export default App;
