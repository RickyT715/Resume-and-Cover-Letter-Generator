import { useState, useEffect } from 'react';
import { Play, Download, AlertCircle, FileText } from 'lucide-react';
import { useTaskStore } from '../store/taskStore';
import { ProgressDisplay } from './ProgressDisplay';

const API_URL = '/api';

export function TaskPanel() {
  const { activeTaskId, tasks, updateTask, updateTaskJobDescription } =
    useTaskStore();
  const activeTask = tasks.find((t) => t.id === activeTaskId);
  const [jobDescription, setJobDescription] = useState('');
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (activeTask) {
      setJobDescription(activeTask.job_description);
      setError(null);
    }
  }, [activeTaskId, activeTask]);

  const handleJobDescriptionChange = (value: string) => {
    setJobDescription(value);
    if (activeTask && activeTask.status === 'pending') {
      updateTaskJobDescription(activeTask.id, value);
    }
  };

  const handleStartTask = async () => {
    if (!activeTask || !jobDescription.trim()) {
      setError('Please enter a job description');
      return;
    }

    setIsStarting(true);
    setError(null);

    try {
      // First update the job description on the server
      const updateResponse = await fetch(
        `${API_URL}/tasks/${activeTask.id}/job-description`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ job_description: jobDescription }),
        }
      );

      if (!updateResponse.ok) {
        const data = await updateResponse.json();
        throw new Error(data.detail || 'Failed to update job description');
      }

      // Update local state
      updateTask(activeTask.id, {
        job_description: jobDescription,
        status: 'running',
      });

      // Start the task
      const startResponse = await fetch(
        `${API_URL}/tasks/${activeTask.id}/start`,
        {
          method: 'POST',
        }
      );

      if (!startResponse.ok) {
        const data = await startResponse.json();
        throw new Error(data.detail || 'Failed to start task');
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'An error occurred');
      // Reset task status if it was changed
      if (activeTask) {
        updateTask(activeTask.id, { status: 'pending' });
      }
    } finally {
      setIsStarting(false);
    }
  };

  if (!activeTask) {
    return (
      <div className="flex-1 flex items-center justify-center bg-gray-50">
        <div className="text-center text-gray-500">
          <FileText className="w-16 h-16 mx-auto mb-4 opacity-30" />
          <p className="text-lg font-medium">No task selected</p>
          <p className="text-sm mt-1">
            Create a new task or select one from the sidebar
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden bg-gray-50">
      {/* Header */}
      <div className="px-6 py-4 bg-white border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-800">
              Task {activeTask.task_number}
            </h2>
            <p className="text-sm text-gray-500 mt-0.5">
              Status:{' '}
              <span
                className={`font-medium ${
                  activeTask.status === 'completed'
                    ? 'text-green-600'
                    : activeTask.status === 'failed'
                    ? 'text-red-600'
                    : activeTask.status === 'running'
                    ? 'text-blue-600'
                    : 'text-gray-600'
                }`}
              >
                {activeTask.status.charAt(0).toUpperCase() +
                  activeTask.status.slice(1)}
              </span>
            </p>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Job Description Input */}
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-gray-50 border-b border-gray-200">
            <label className="block text-sm font-medium text-gray-700">
              Job Description
            </label>
          </div>
          <div className="p-4">
            <textarea
              value={jobDescription}
              onChange={(e) => handleJobDescriptionChange(e.target.value)}
              disabled={activeTask.status !== 'pending'}
              placeholder="Paste the job description here..."
              className="w-full h-56 px-4 py-3 border border-gray-300 rounded-lg resize-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:bg-gray-50 disabled:text-gray-500 text-sm leading-relaxed"
            />

            {error && (
              <div className="mt-3 flex items-center gap-2 text-red-600 text-sm">
                <AlertCircle className="w-4 h-4" />
                {error}
              </div>
            )}

            {activeTask.status === 'pending' && (
              <button
                onClick={handleStartTask}
                disabled={!jobDescription.trim() || isStarting}
                className="mt-4 flex items-center gap-2 px-5 py-2.5 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors font-medium"
              >
                {isStarting ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    Starting...
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4" />
                    Start Task
                  </>
                )}
              </button>
            )}
          </div>
        </div>

        {/* Progress Display */}
        {activeTask.status !== 'pending' && (
          <ProgressDisplay task={activeTask} />
        )}

        {/* Error Display */}
        {activeTask.status === 'failed' && activeTask.error_message && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
              <div>
                <h3 className="font-medium text-red-800">Task Failed</h3>
                <p className="text-sm text-red-600 mt-1">
                  {activeTask.error_message}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Download Links */}
        {activeTask.status === 'completed' && (
          <div className="bg-green-50 border border-green-200 rounded-xl p-5">
            <h3 className="font-semibold text-green-800 mb-4 flex items-center gap-2">
              <CheckCircleIcon />
              Files Ready for Download
            </h3>
            <div className="flex flex-wrap gap-4">
              <a
                href={`${API_URL}/tasks/${activeTask.id}/resume`}
                download
                className="flex items-center gap-2 px-5 py-2.5 bg-white border border-green-300 rounded-lg text-green-700 hover:bg-green-50 transition-colors font-medium shadow-sm"
              >
                <Download className="w-4 h-4" />
                Download Resume (PDF)
              </a>
              <a
                href={`${API_URL}/tasks/${activeTask.id}/cover-letter`}
                download
                className="flex items-center gap-2 px-5 py-2.5 bg-white border border-green-300 rounded-lg text-green-700 hover:bg-green-50 transition-colors font-medium shadow-sm"
              >
                <Download className="w-4 h-4" />
                Download Cover Letter (PDF)
              </a>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function CheckCircleIcon() {
  return (
    <svg
      className="w-5 h-5 text-green-600"
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
      />
    </svg>
  );
}
