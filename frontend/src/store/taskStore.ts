import { create } from 'zustand';
import { Task, ProgressUpdate, TaskStatus } from '../types/task';

interface TaskStore {
  tasks: Task[];
  activeTaskId: string | null;

  // Actions
  addTask: (task: Task) => void;
  setActiveTask: (taskId: string | null) => void;
  updateTaskProgress: (update: ProgressUpdate) => void;
  updateTask: (taskId: string, updates: Partial<Task>) => void;
  updateTaskJobDescription: (taskId: string, jobDescription: string) => void;
  getActiveTask: () => Task | undefined;
}

export const useTaskStore = create<TaskStore>((set, get) => ({
  tasks: [],
  activeTaskId: null,

  addTask: (task) =>
    set((state) => ({
      tasks: [...state.tasks, task],
      activeTaskId: task.id,
    })),

  setActiveTask: (taskId) => set({ activeTaskId: taskId }),

  updateTaskProgress: (update) =>
    set((state) => ({
      tasks: state.tasks.map((task) => {
        if (task.id !== update.task_id) return task;

        // Determine new task status based on step completion
        let newTaskStatus = task.status;
        if (update.status === 'failed') {
          newTaskStatus = 'failed';
        } else if (update.status === 'completed') {
          // Task is complete when:
          // - create_cover_pdf completes (if cover letter is enabled)
          // - compile_latex completes (if cover letter is disabled)
          const isLastStep = task.generate_cover_letter 
            ? update.step === 'create_cover_pdf'
            : update.step === 'compile_latex';
          
          if (isLastStep) {
            newTaskStatus = 'completed';
          }
        } else if (update.status === 'running' && task.status === 'pending') {
          newTaskStatus = 'running';
        }

        return {
          ...task,
          status: newTaskStatus,
          steps: task.steps.map((step) => {
            if (step.step !== update.step) return step;
            return {
              ...step,
              status: update.status as TaskStatus,
              message: update.message,
              attempt: update.attempt,
            };
          }),
        };
      }),
    })),

  updateTask: (taskId, updates) =>
    set((state) => ({
      tasks: state.tasks.map((task) =>
        task.id === taskId ? { ...task, ...updates } : task
      ),
    })),

  updateTaskJobDescription: (taskId, jobDescription) =>
    set((state) => ({
      tasks: state.tasks.map((task) =>
        task.id === taskId ? { ...task, job_description: jobDescription } : task
      ),
    })),

  getActiveTask: () => {
    const state = get();
    return state.tasks.find((t) => t.id === state.activeTaskId);
  },
}));
