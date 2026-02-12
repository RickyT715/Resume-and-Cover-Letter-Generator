import { useState, useEffect } from 'react';
import { Settings, Save, RefreshCw, X, ChevronDown, ChevronUp } from 'lucide-react';
import { useTaskStore } from '../store/taskStore';
import { Template } from '../types/task';

interface AppSettings {
  gemini_api_key: string;
  gemini_model: string;
  gemini_temperature: number | null;
  gemini_top_k: number | null;
  gemini_top_p: number | null;
  gemini_max_output_tokens: number | null;
  gemini_thinking_level: string;
  gemini_enable_search: boolean;
  enforce_resume_one_page: boolean;
  enforce_cover_letter_one_page: boolean;
  max_page_retry_attempts: number;
  generate_cover_letter: boolean;
  max_latex_retries: number;
  default_template_id: string;
}

interface SettingsPanelProps {
  isOpen: boolean;
  onClose: () => void;
}

export function SettingsPanel({ isOpen, onClose }: SettingsPanelProps) {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [templates, setTemplates] = useState<Template[]>([]);
  const addToast = useTaskStore((state) => state.addToast);
  const [expandedSections, setExpandedSections] = useState({
    api: true,
    generation: true,
    validation: true,
  });

  useEffect(() => {
    if (isOpen) {
      loadSettings();
      fetch('/api/templates')
        .then((r) => r.ok ? r.json() : [])
        .then(setTemplates)
        .catch(() => {});
    }
  }, [isOpen]);

  const loadSettings = async () => {
    setLoading(true);
    try {
      const response = await fetch('/api/settings');
      if (response.ok) {
        const data = await response.json();
        setSettings(data);
      }
    } catch (error) {
      console.error('Failed to load settings:', error);
      addToast('error', 'Failed to load settings');
    } finally {
      setLoading(false);
    }
  };

  const saveSettings = async () => {
    if (!settings) return;

    setSaving(true);

    try {
      const response = await fetch('/api/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
      });

      if (response.ok) {
        addToast('success', 'Settings saved successfully!');
      } else {
        throw new Error('Failed to save settings');
      }
    } catch (error) {
      console.error('Failed to save settings:', error);
      addToast('error', 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  const resetSettings = async () => {
    if (!confirm('Are you sure you want to reset all settings to defaults?')) return;

    setLoading(true);
    try {
      const response = await fetch('/api/settings/reset', { method: 'POST' });
      if (response.ok) {
        const data = await response.json();
        setSettings(data);
        addToast('success', 'Settings reset to defaults');
      }
    } catch (error) {
      console.error('Failed to reset settings:', error);
      addToast('error', 'Failed to reset settings');
    } finally {
      setLoading(false);
    }
  };

  const toggleSection = (section: keyof typeof expandedSections) => {
    setExpandedSections(prev => ({ ...prev, [section]: !prev[section] }));
  };

  const updateSetting = <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => {
    setSettings(prev => prev ? { ...prev, [key]: value } : null);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-750">
          <div className="flex items-center gap-2">
            <Settings className="w-5 h-5 text-gray-600 dark:text-gray-400" />
            <h2 className="text-lg font-semibold text-gray-800 dark:text-gray-100">Application Settings</h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 hover:bg-gray-200 dark:hover:bg-gray-600 rounded text-gray-500 dark:text-gray-400"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-4 overflow-y-auto max-h-[calc(90vh-120px)]">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <RefreshCw className="w-6 h-6 animate-spin text-blue-500" />
            </div>
          ) : settings ? (
            <div className="space-y-4">
              {/* API Settings Section */}
              <div className="border border-gray-200 dark:border-gray-700 rounded-lg">
                <button
                  onClick={() => toggleSection('api')}
                  className="w-full flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-750 hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-800 dark:text-gray-200 rounded-t-lg"
                >
                  <span className="font-medium">API Configuration</span>
                  {expandedSections.api ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </button>
                {expandedSections.api && (
                  <div className="p-4 space-y-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Gemini API Key
                      </label>
                      <input
                        type="password"
                        value={settings.gemini_api_key || ''}
                        onChange={(e) => updateSetting('gemini_api_key', e.target.value)}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                        placeholder="Enter your Gemini API key"
                      />
                      <p className="text-xs text-orange-600 dark:text-orange-400 mt-1">
                        Changing API key requires server restart to take effect
                      </p>
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Model
                      </label>
                      <select
                        value={settings.gemini_model || 'gemini-3-pro-preview'}
                        onChange={(e) => updateSetting('gemini_model', e.target.value)}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                      >
                        <option value="gemini-3-pro-preview">Gemini 3 Pro (Preview)</option>
                        <option value="gemini-2.5-pro">Gemini 2.5 Pro</option>
                        <option value="gemini-2.5-flash">Gemini 2.5 Flash</option>
                      </select>
                      <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                        Other settings apply immediately without restart
                      </p>
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Thinking Level
                      </label>
                      <select
                        value={settings.gemini_thinking_level || 'high'}
                        onChange={(e) => updateSetting('gemini_thinking_level', e.target.value)}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                      >
                        <option value="low">Low (Faster)</option>
                        <option value="high">High (Better Quality)</option>
                      </select>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        id="enable_search"
                        checked={settings.gemini_enable_search || false}
                        onChange={(e) => updateSetting('gemini_enable_search', e.target.checked)}
                        className="w-4 h-4 text-blue-600 rounded"
                      />
                      <label htmlFor="enable_search" className="text-sm text-gray-700 dark:text-gray-300">
                        Enable Google Search Grounding
                      </label>
                    </div>
                  </div>
                )}
              </div>

              {/* Generation Settings Section */}
              <div className="border border-gray-200 dark:border-gray-700 rounded-lg">
                <button
                  onClick={() => toggleSection('generation')}
                  className="w-full flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-750 hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-800 dark:text-gray-200"
                >
                  <span className="font-medium">Generation Settings</span>
                  {expandedSections.generation ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </button>
                {expandedSections.generation && (
                  <div className="p-4 space-y-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Temperature (0.0 - 2.0)
                      </label>
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="2"
                        value={settings.gemini_temperature ?? ''}
                        onChange={(e) => updateSetting('gemini_temperature', e.target.value ? parseFloat(e.target.value) : null)}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                        placeholder="Leave empty for default (1.0)"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Max Output Tokens
                      </label>
                      <input
                        type="number"
                        value={settings.gemini_max_output_tokens ?? ''}
                        onChange={(e) => updateSetting('gemini_max_output_tokens', e.target.value ? parseInt(e.target.value) : null)}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                        placeholder="Leave empty for default"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Max LaTeX Retries
                      </label>
                      <input
                        type="number"
                        min="1"
                        max="10"
                        value={settings.max_latex_retries || 3}
                        onChange={(e) => updateSetting('max_latex_retries', parseInt(e.target.value))}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                      />
                    </div>
                    {templates.length > 0 && (
                      <div>
                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                          Default Resume Template
                        </label>
                        <select
                          value={settings.default_template_id || 'classic'}
                          onChange={(e) => updateSetting('default_template_id', e.target.value)}
                          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                        >
                          {templates.map((t) => (
                            <option key={t.id} value={t.id}>{t.name} - {t.description}</option>
                          ))}
                        </select>
                        <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                          Template used for new tasks by default
                        </p>
                      </div>
                    )}
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        id="generate_cover_letter"
                        checked={settings.generate_cover_letter !== false}
                        onChange={(e) => updateSetting('generate_cover_letter', e.target.checked)}
                        className="w-4 h-4 text-blue-600 rounded"
                      />
                      <label htmlFor="generate_cover_letter" className="text-sm text-gray-700 dark:text-gray-300">
                        Generate Cover Letter by Default
                      </label>
                    </div>
                  </div>
                )}
              </div>

              {/* Page Validation Section */}
              <div className="border border-gray-200 dark:border-gray-700 rounded-lg">
                <button
                  onClick={() => toggleSection('validation')}
                  className="w-full flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-750 hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-800 dark:text-gray-200"
                >
                  <span className="font-medium">Page Length Validation</span>
                  {expandedSections.validation ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </button>
                {expandedSections.validation && (
                  <div className="p-4 space-y-4">
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        id="enforce_resume_one_page"
                        checked={settings.enforce_resume_one_page !== false}
                        onChange={(e) => updateSetting('enforce_resume_one_page', e.target.checked)}
                        className="w-4 h-4 text-blue-600 rounded"
                      />
                      <label htmlFor="enforce_resume_one_page" className="text-sm text-gray-700 dark:text-gray-300">
                        Enforce Resume is 1 Page
                      </label>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        id="enforce_cover_letter_one_page"
                        checked={settings.enforce_cover_letter_one_page !== false}
                        onChange={(e) => updateSetting('enforce_cover_letter_one_page', e.target.checked)}
                        className="w-4 h-4 text-blue-600 rounded"
                      />
                      <label htmlFor="enforce_cover_letter_one_page" className="text-sm text-gray-700 dark:text-gray-300">
                        Enforce Cover Letter is 1 Page
                      </label>
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                        Max Page Retry Attempts
                      </label>
                      <input
                        type="number"
                        min="1"
                        max="10"
                        value={settings.max_page_retry_attempts || 3}
                        onChange={(e) => updateSetting('max_page_retry_attempts', parseInt(e.target.value))}
                        className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100"
                      />
                      <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                        Number of times to retry if document exceeds 1 page
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500 dark:text-gray-400">
              Failed to load settings
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-4 border-t border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-750">
          <button
            onClick={resetSettings}
            className="px-4 py-2 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600 rounded-lg flex items-center gap-2"
          >
            <RefreshCw className="w-4 h-4" />
            Reset to Defaults
          </button>
          <div className="flex gap-2">
            <button
              onClick={onClose}
              className="px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-300"
            >
              Cancel
            </button>
            <button
              onClick={saveSettings}
              disabled={saving}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2"
            >
              <Save className="w-4 h-4" />
              {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
