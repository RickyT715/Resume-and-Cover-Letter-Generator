import { CheckCircle, XCircle, Loader2, Circle } from 'lucide-react';
import { Task, StepProgress, TaskStatus } from '../types/task';

const STEP_LABELS: Record<string, string> = {
  generate_resume: 'Generating Resume with AI',
  compile_latex: 'Compiling LaTeX to PDF',
  extract_text: 'Extracting Text from PDF',
  generate_cover_letter: 'Generating Cover Letter with AI',
  create_cover_pdf: 'Creating Cover Letter PDF',
};

const STEP_DESCRIPTIONS: Record<string, string> = {
  generate_resume: 'Using Gemini 3 Pro to create a tailored LaTeX resume',
  compile_latex: 'Converting LaTeX code to PDF format',
  extract_text: 'Reading resume content for cover letter generation',
  generate_cover_letter: 'Creating a personalized cover letter',
  create_cover_pdf: 'Formatting and saving the cover letter as PDF',
};

interface ProgressDisplayProps {
  task: Task;
}

export function ProgressDisplay({ task }: ProgressDisplayProps) {
  const getStepIcon = (step: StepProgress) => {
    switch (step.status) {
      case 'completed':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case 'failed':
        return <XCircle className="w-5 h-5 text-red-500" />;
      case 'running':
        return <Loader2 className="w-5 h-5 text-blue-500 animate-spin" />;
      default:
        return <Circle className="w-5 h-5 text-gray-300" />;
    }
  };

  const getStepStyles = (status: TaskStatus) => {
    switch (status) {
      case 'completed':
        return 'bg-green-50 border-green-200';
      case 'failed':
        return 'bg-red-50 border-red-200';
      case 'running':
        return 'bg-blue-50 border-blue-200';
      default:
        return 'bg-gray-50 border-gray-200';
    }
  };

  const completedSteps = task.steps.filter(
    (s) => s.status === 'completed'
  ).length;
  const totalSteps = task.steps.length;
  const progressPercent = Math.round((completedSteps / totalSteps) * 100);

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
      <div className="px-4 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
        <h3 className="font-medium text-gray-800">Progress</h3>
        <span className="text-sm text-gray-500">
          {completedSteps} of {totalSteps} steps completed ({progressPercent}%)
        </span>
      </div>

      {/* Progress bar */}
      <div className="h-1 bg-gray-200">
        <div
          className="h-full bg-blue-500 transition-all duration-500"
          style={{ width: `${progressPercent}%` }}
        />
      </div>

      <div className="p-4 space-y-3">
        {task.steps.map((step, index) => (
          <div
            key={step.step}
            className={`flex items-start gap-3 p-3 rounded-lg border transition-colors ${getStepStyles(
              step.status
            )}`}
          >
            <div className="flex-shrink-0 mt-0.5">{getStepIcon(step)}</div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-gray-700">
                  Step {index + 1}: {STEP_LABELS[step.step]}
                </span>
                {step.attempt > 0 && step.step === 'compile_latex' && (
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full ${
                      step.attempt > 1
                        ? 'bg-yellow-100 text-yellow-700'
                        : 'bg-gray-100 text-gray-600'
                    }`}
                  >
                    Attempt {step.attempt}/3
                    {step.attempt > 1 && ' (with error feedback)'}
                  </span>
                )}
              </div>
              <p className="text-xs text-gray-500 mt-0.5">
                {STEP_DESCRIPTIONS[step.step]}
              </p>
              {step.message && (
                <p
                  className={`text-sm mt-1 ${
                    step.status === 'failed'
                      ? 'text-red-600'
                      : step.status === 'running'
                      ? 'text-blue-600'
                      : 'text-gray-600'
                  }`}
                >
                  {step.message}
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
