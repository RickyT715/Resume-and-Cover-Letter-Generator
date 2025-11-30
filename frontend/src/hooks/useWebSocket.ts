import { useEffect, useRef, useCallback, useState } from 'react';
import { useTaskStore } from '../store/taskStore';
import { WebSocketMessage } from '../types/task';

const getWsUrl = () => {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = window.location.hostname;
  // In development, connect to backend on port 8000
  const port = import.meta.env.DEV ? '8000' : window.location.port;
  return `${protocol}//${host}:${port}/ws`;
};

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const updateTaskProgress = useTaskStore((state) => state.updateTaskProgress);
  const updateTask = useTaskStore((state) => state.updateTask);

  const fetchTaskDetails = useCallback(
    async (taskId: string) => {
      try {
        const response = await fetch(`/api/tasks/${taskId}`);
        if (response.ok) {
          const task = await response.json();
          updateTask(taskId, task);
        }
      } catch (e) {
        console.error('Failed to fetch task details:', e);
      }
    },
    [updateTask]
  );

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const wsUrl = getWsUrl();
    console.log('Connecting to WebSocket:', wsUrl);

    try {
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        console.log('WebSocket connected');
        setIsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);

          if (message.type === 'progress') {
            const update = message.data;
            updateTaskProgress(update);

            // If task completed or failed, fetch full task details
            if (
              (update.status === 'completed' &&
                update.step === 'create_cover_pdf') ||
              update.status === 'failed'
            ) {
              fetchTaskDetails(update.task_id);
            }
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
        }
      };

      ws.onclose = () => {
        console.log('WebSocket disconnected');
        setIsConnected(false);
        wsRef.current = null;

        // Reconnect after delay
        if (reconnectTimeoutRef.current) {
          clearTimeout(reconnectTimeoutRef.current);
        }
        reconnectTimeoutRef.current = window.setTimeout(() => {
          console.log('Attempting to reconnect...');
          connect();
        }, 3000);
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        setIsConnected(false);
      };

      wsRef.current = ws;
    } catch (e) {
      console.error('Failed to create WebSocket:', e);
      setIsConnected(false);
    }
  }, [updateTaskProgress, fetchTaskDetails]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      wsRef.current?.close();
    };
  }, [connect]);

  return { isConnected };
}
