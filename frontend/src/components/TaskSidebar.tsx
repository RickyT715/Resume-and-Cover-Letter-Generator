import { Plus, FileText, CheckCircle, XCircle, Loader2 } from 'lucide-react';
import { useTaskStore } from '../store/taskStore';
import { TaskStatus } from '../types/task';

const API_URL = '/api';

export function TaskSidebar() {
  const { tasks, activeTaskId, setActiveTask, addTask } = useTaskStore();

  const handleAddTask = async () => {
    try {
      const response = await fetch(`${API_URL}/tasks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_description: '' }),
      });
      if (response.ok) {
        const task = await response.json();
        addTask(task);
      } else {
        console.error('Failed to create task');
      }
    } catch (e) {
      console.error('Failed to create task:', e);
    }
  };

  const getStatusIcon = (status: TaskStatus) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />;
      case 'running':
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />;
      default:
        return <FileText className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStatusBadge = (status: TaskStatus) => {
    const colors = {
      pending: 'bg-gray-100 text-gray-600',
      running: 'bg-blue-100 text-blue-600',
      completed: 'bg-green-100 text-green-600',
      failed: 'bg-red-100 text-red-600',
    };
    return (
      <span
        className={`text-xs px-2 py-0.5 rounded-full ${colors[status]}`}
      >
        {status}
      </span>
    );
  };

  return (
    <div className="w-72 bg-white border-r border-gray-200 flex flex-col">
      <div className="p-4 border-b border-gray-200">
        <h1 className="text-lg font-semibold text-gray-800">
          Resume Generator
        </h1>
        <p className="text-xs text-gray-500 mt-1">
          Powered by Gemini 3 Pro
        </p>
      </div>

      <div className="flex-1 overflow-y-auto p-2">
        {tasks.length === 0 ? (
          <div className="text-center text-gray-400 py-8">
            <FileText className="w-12 h-12 mx-auto mb-2 opacity-50" />
            <p className="text-sm">No tasks yet</p>
            <p className="text-xs">Click "Add Task" to get started</p>
          </div>
        ) : (
          tasks.map((task) => (
            <button
              key={task.id}
              onClick={() => setActiveTask(task.id)}
              className={`w-full flex items-center gap-3 px-3 py-3 rounded-lg mb-1 transition-colors text-left ${
                activeTaskId === task.id
                  ? 'bg-blue-50 border border-blue-200'
                  : 'hover:bg-gray-50 border border-transparent'
              }`}
            >
              {getStatusIcon(task.status)}
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-gray-700">
                    Task {task.task_number}
                  </span>
                  {getStatusBadge(task.status)}
                </div>
                {task.job_description && (
                  <p className="text-xs text-gray-500 truncate mt-0.5">
                    {task.job_description.slice(0, 50)}
                    {task.job_description.length > 50 ? '...' : ''}
                  </p>
                )}
              </div>
            </button>
          ))
        )}
      </div>

      <div className="p-3 border-t border-gray-200">
        <button
          onClick={handleAddTask}
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium"
        >
          <Plus className="w-4 h-4" />
          Add Task
        </button>
      </div>
    </div>
  );
}
