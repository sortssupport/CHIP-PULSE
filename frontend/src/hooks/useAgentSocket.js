import { useState, useEffect, useRef, useCallback } from 'react';

const INITIAL_STATE = {
  planning: {},
  execution: {},
  evaluation: {},
  results: {},
  pipeline: {},
  _meta: {
    runStartTime: null,
    isRunning: false,
    connected: false,
  }
};

/**
 * Connects to the agent's WebSocket for real-time pipeline events.
 * Falls back to polling /api/{proto}/pipeline-state every 2s if WS has no events.
 */
export function useAgentSocket(port = 8000, proto = null) {
  const [state, setState] = useState(INITIAL_STATE);
  const ws = useRef(null);
  const reconnectTimer = useRef(null);
  const pollTimer = useRef(null);
  const lastEventTime = useRef(0);
  const inferredProto = proto || inferProtoFromPort(port);

  function inferProtoFromPort(p) {
    const map = { 8000: 'uart', 8001: 'spi', 8002: 'i2c', 8003: 'can', 8004: 'gpio', 8005: 'ethernet', 8006: 'usb', 8007: 'pcie', 8008: 'emmc', 8009: 'hdmi', 8010: 'edp', 8011: 'tft', 8012: 'flasher', 8013: 'adc', 8014: 'dac', 8015: 'pwm' };
    return map[p] || 'uart';
  }

  // Apply a pipeline event (from WS or polling) to React state
  const applyEvent = useCallback((msg) => {
    const { stage, substage, status, data } = msg;
    if (!stage || !substage) return;

    setState(prev => {
      const newState = { ...prev };

      if (status === 'running' && !prev._meta.isRunning) {
        newState._meta = { ...prev._meta, runStartTime: Date.now(), isRunning: true };
      }

      newState[stage] = {
        ...prev[stage],
        [substage]: { status, data, timestamp: Date.now() }
      };

      if (stage === 'pipeline' && substage === 'global') {
        newState._meta = { ...newState._meta, isRunning: false };
      }
      if (stage === 'results' && substage === 'report' && status === 'done') {
        newState._meta = { ...newState._meta, isRunning: false };
      }

      return newState;
    });
  }, []);

  // Apply full pipeline state from polling response
  const applyPollState = useCallback((pipelineState, isRunning) => {
    if (!pipelineState || Object.keys(pipelineState).length === 0) return;

    setState(prev => {
      const newState = { ...prev };
      newState._meta = { ...prev._meta, isRunning };

      // Check if later stages (evaluation or results) are done
      const isResultsDone = pipelineState.results?.status_calc?.status === 'done' || 
                            pipelineState.results?.report?.status === 'done' ||
                            pipelineState.results?.summary?.status === 'done';

      // Merge all stage states from server
      for (const [stage, substages] of Object.entries(pipelineState)) {
        newState[stage] = { ...(prev[stage] || {}) };
        for (const [substage, substageData] of Object.entries(substages)) {
          let reconciledData = { ...substageData };

          // STRONG FIX: If results are completed, execution CANNOT be running or 0
          if (isResultsDone && stage === 'execution') {
            if (reconciledData.status === 'running') {
              reconciledData.status = 'done';
            }
            if (reconciledData.data) {
              const total = reconciledData.data.total || 0;
              if (total > 0 && (!reconciledData.data.completed || reconciledData.data.completed === 0)) {
                reconciledData.data = {
                  ...reconciledData.data,
                  completed: total,
                  estimated_remaining_s: 0
                };
              }
            }
          }

          newState[stage][substage] = {
            ...reconciledData,
            timestamp: Date.now()
          };
        }
      }

      return newState;
    });
  }, []);

  // Fetch pipeline state immediately
  const fetchStateNow = useCallback(async () => {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/api/${inferredProto}/pipeline-state`, {
        signal: AbortSignal.timeout(2500)
      });
      if (!r.ok) return;
      const { pipeline_state, is_running } = await r.json();
      applyPollState(pipeline_state, is_running);
    } catch {
      // Ignore initial fetch errors
    }
  }, [port, inferredProto, applyPollState]);

  // Start polling fallback — queries pipeline-state every 2s
  const startPolling = useCallback(() => {
    if (pollTimer.current) return; // Already polling

    pollTimer.current = setInterval(async () => {
      // Only poll if no WS event in last 3 seconds
      if (Date.now() - lastEventTime.current < 3000) return;

      try {
        const r = await fetch(`http://127.0.0.1:${port}/api/${inferredProto}/pipeline-state`, {
          signal: AbortSignal.timeout(2000)
        });
        if (!r.ok) return;
        const { pipeline_state, is_running } = await r.json();
        applyPollState(pipeline_state, is_running);

        // Stop polling if pipeline is done
        if (!is_running && pipeline_state && Object.keys(pipeline_state).length > 0) {
          setTimeout(() => {
            if (pollTimer.current) {
              clearInterval(pollTimer.current);
              pollTimer.current = null;
            }
          }, 5000);
        }
      } catch {
        // Ignore poll errors silently
      }
    }, 2000);
  }, [port, inferredProto, applyPollState]);

  const stopPolling = useCallback(() => {
    if (pollTimer.current) {
      clearInterval(pollTimer.current);
      pollTimer.current = null;
    }
  }, []);

  const connect = useCallback(() => {
    if (ws.current && ws.current.readyState === WebSocket.OPEN) return;

    ws.current = new WebSocket(`ws://127.0.0.1:${port}/ws/pipeline`);

    ws.current.onopen = () => {
      setState(prev => ({
        ...prev,
        _meta: { ...prev._meta, connected: true }
      }));
    };

    ws.current.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        lastEventTime.current = Date.now();
        applyEvent(msg);
      } catch (e) {
        console.error('WS Parse error', e);
      }
    };

    ws.current.onclose = () => {
      setState(prev => ({
        ...prev,
        _meta: { ...prev._meta, connected: false }
      }));
      reconnectTimer.current = setTimeout(connect, 3000);
    };

    ws.current.onerror = () => {
      ws.current.close();
    };
  }, [port, applyEvent]);

  useEffect(() => {
    connect();
    // Fetch state immediately upon opening popup so user sees test cases with ZERO delay
    fetchStateNow();
    startPolling();
    return () => {
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (ws.current) ws.current.close();
      stopPolling();
    };
  }, [connect, fetchStateNow, startPolling, stopPolling]);

  const resetState = useCallback(() => {
    lastEventTime.current = 0; // Force polling to activate immediately after reset
    setState(prev => ({
      ...INITIAL_STATE,
      _meta: { ...INITIAL_STATE._meta, connected: prev._meta.connected }
    }));
    // Restart polling to catch new run events immediately
    stopPolling();
    startPolling();
  }, [startPolling, stopPolling]);

  return { state, resetState };
}
