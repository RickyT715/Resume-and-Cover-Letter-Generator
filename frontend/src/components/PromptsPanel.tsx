import { useState, useEffect } from 'react';
import { FileText, Save, RefreshCw, X } from 'lucide-react';

interface Prompts {
  resume_prompt: string;
  cover_letter_prompt: string;
  user_information: string;
  resume_format: string;
}

const PROMPT_LABELS: Record<keyof Prompts, { title: string; description: string }> = {
  resume_prompt: {
    title: 'Resume Prompt',
    description: 'Main prompt for generating resumes. Uses {{user_information}} and {{latex_template}} placeholders.',
  },
  cover_letter_prompt: {
    title: 'Cover Letter Prompt',
    description: 'Prompt for generating cover letters. Uses {{RESUME_CONTENT}} and {{JOB_DESCRIPTION}} placeholders.',
  },
  user_information: {
    title: 'User Information',
    description: 'Your personal information (education, experience, projects, skills). Replaces {{user_information}} in resume prompt.',
  },
  resume_format: {
    title: 'Resume Format (LaTeX Template)',
    description: 'LaTeX template for resume formatting. Replaces {{latex_template}} in resume prompt.',
  },
};

interface PromptsPanelProps {
  isOpen: boolean;
  onClose: () => void;
}

export function PromptsPanel({ isOpen, onClose }: PromptsPanelProps) {
  const [prompts, setPrompts] = useState<Prompts | null>(null);
  const [activeTab, setActiveTab] = useState<keyof Prompts>('user_information');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    if (isOpen) {
      loadPrompts();
    }
  }, [isOpen]);

  const loadPrompts = async () => {
    setLoading(true);
    try {
      const response = await fetch('/api/prompts');
      if (response.ok) {
        const data = await response.json();
        setPrompts(data);
        setHasChanges(false);
      }
    } catch (error) {
      console.error('Failed to load prompts:', error);
      setMessage({ type: 'error', text: 'Failed to load prompts' });
    } finally {
      setLoading(false);
    }
  };

  const savePrompt = async (key: keyof Prompts) => {
    if (!prompts) return;
    
    setSaving(true);
    setMessage(null);
    
    try {
      const response = await fetch(`/api/prompts/${key}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: prompts[key] }),
      });
      
      if (response.ok) {
        setMessage({ type: 'success', text: `${PROMPT_LABELS[key].title} saved successfully!` });
        setHasChanges(false);
        setTimeout(() => setMessage(null), 3000);
      } else {
        throw new Error('Failed to save prompt');
      }
    } catch (error) {
      console.error('Failed to save prompt:', error);
      setMessage({ type: 'error', text: 'Failed to save prompt' });
    } finally {
      setSaving(false);
    }
  };

  const updatePrompt = (key: keyof Prompts, value: string) => {
    setPrompts(prev => prev ? { ...prev, [key]: value } : null);
    setHasChanges(true);
  };

  const reloadPrompts = async () => {
    if (hasChanges && !confirm('You have unsaved changes. Reload anyway?')) return;
    
    setLoading(true);
    try {
      await fetch('/api/prompts/reload', { method: 'POST' });
      await loadPrompts();
      setMessage({ type: 'success', text: 'Prompts reloaded from files' });
    } catch (error) {
      console.error('Failed to reload prompts:', error);
      setMessage({ type: 'error', text: 'Failed to reload prompts' });
    } finally {
      setLoading(false);
    }
  };

  const handleClose = () => {
    if (hasChanges && !confirm('You have unsaved changes. Close anyway?')) return;
    onClose();
  };

  if (!isOpen) return null;

  const tabs: (keyof Prompts)[] = ['user_information', 'resume_format', 'resume_prompt', 'cover_letter_prompt'];

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-5xl max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b bg-gray-50">
          <div className="flex items-center gap-2">
            <FileText className="w-5 h-5 text-gray-600" />
            <h2 className="text-lg font-semibold">Edit Prompts</h2>
          </div>
          <button
            onClick={handleClose}
            className="p-1 hover:bg-gray-200 rounded"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b bg-gray-50">
          {tabs.map((key) => (
            <button
              key={key}
              onClick={() => setActiveTab(key)}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                activeTab === key
                  ? 'border-blue-500 text-blue-600 bg-white'
                  : 'border-transparent text-gray-600 hover:text-gray-900'
              }`}
            >
              {PROMPT_LABELS[key].title}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="p-4 h-[calc(90vh-200px)] flex flex-col">
          {loading ? (
            <div className="flex items-center justify-center py-8 flex-1">
              <RefreshCw className="w-6 h-6 animate-spin text-blue-500" />
            </div>
          ) : prompts ? (
            <>
              {/* Message */}
              {message && (
                <div className={`p-3 rounded-lg mb-4 ${
                  message.type === 'success' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                }`}>
                  {message.text}
                </div>
              )}

              {/* Description */}
              <div className="mb-3 p-3 bg-blue-50 rounded-lg text-sm text-blue-800">
                <strong>{PROMPT_LABELS[activeTab].title}:</strong> {PROMPT_LABELS[activeTab].description}
              </div>

              {/* Editor */}
              <div className="flex-1 relative">
                <textarea
                  value={prompts[activeTab] || ''}
                  onChange={(e) => updatePrompt(activeTab, e.target.value)}
                  className="w-full h-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 font-mono text-sm resize-none"
                  placeholder={`Enter ${PROMPT_LABELS[activeTab].title.toLowerCase()}...`}
                />
              </div>

              {/* Character count */}
              <div className="mt-2 text-xs text-gray-500 text-right">
                {prompts[activeTab]?.length || 0} characters
              </div>
            </>
          ) : (
            <div className="text-center py-8 text-gray-500 flex-1">
              Failed to load prompts
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-4 border-t bg-gray-50">
          <button
            onClick={reloadPrompts}
            className="px-4 py-2 text-gray-600 hover:bg-gray-200 rounded-lg flex items-center gap-2"
          >
            <RefreshCw className="w-4 h-4" />
            Reload from Files
          </button>
          <div className="flex items-center gap-4">
            {hasChanges && (
              <span className="text-sm text-orange-600">Unsaved changes</span>
            )}
            <div className="flex gap-2">
              <button
                onClick={handleClose}
                className="px-4 py-2 border rounded-lg hover:bg-gray-100"
              >
                Close
              </button>
              <button
                onClick={() => savePrompt(activeTab)}
                disabled={saving || !hasChanges}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2"
              >
                <Save className="w-4 h-4" />
                {saving ? 'Saving...' : `Save ${PROMPT_LABELS[activeTab].title}`}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
