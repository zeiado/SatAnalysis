import React, { useState, useCallback } from 'react';
import { Toaster, toast } from 'react-hot-toast';
import Sidebar from './components/Sidebar';
import MapPanel from './components/MapPanel';
import ChartsPanel from './components/ChartsPanel';
import { analyzeArea, pollResult, analyzeSimilarity, pollSimilarityResult, extractErrorMessage } from './api';

export default function App() {
  const [regionName, setRegionName] = useState('');
  const [drawnPolygon, setDrawnPolygon] = useState(null);
  const [drawActive, setDrawActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [taskStatus, setTaskStatus] = useState(''); // 'pending' | 'processing' | 'completed' | 'failed'
  const [analysisResult, setAnalysisResult] = useState(null);
  const [flyToLocation, setFlyToLocation] = useState(null);
  const [currentBounds, setCurrentBounds] = useState(null);
  
  // Similarity state
  const [similarityLoading, setSimilarityLoading] = useState(false);
  const [similarityStatus, setSimilarityStatus] = useState('');
  const [similarityResult, setSimilarityResult] = useState(null);

  const handleLocationResult = useCallback((loc) => {
    setFlyToLocation({ ...loc, _ts: Date.now() }); // force effect re-trigger on same location
    setRegionName((prev) =>
      prev ? prev : loc.displayName.split(',').slice(0, 2).join(',').trim()
    );
  }, []);


  const handlePolygonDrawn = useCallback((geometry) => {
    setDrawnPolygon(geometry);
    setDrawActive(false);
  }, []);

  const handleActivateDraw = useCallback(() => {
    setDrawActive(true);
    setDrawnPolygon(null);
    setAnalysisResult(null);
    setTaskStatus('');
  }, []);

  const handleRunAnalysis = useCallback(async () => {
    if (!drawnPolygon) return;

    setLoading(true);
    setAnalysisResult(null);
    setTaskStatus('pending');

    try {
      // Step 1: Fetch buildings from Overpass (browser) + submit job → get task_id
      const { task_id } = await analyzeArea(drawnPolygon, regionName, setTaskStatus);

      // Step 2: Poll until completed (callback updates status label in sidebar)
      const result = await pollResult(task_id, setTaskStatus);

      setAnalysisResult(result);
      setTaskStatus('completed');

      toast.success('Analysis complete!', {
        style: { background: '#1a1d27', color: '#e2e8f0', border: '1px solid #2a2d3a' },
        iconTheme: { primary: '#00d4aa', secondary: '#0f1117' },
      });
    } catch (err) {
      console.error(err);
      setTaskStatus('failed');
      const message = extractErrorMessage(err);
      toast.error(message, {
        style: { background: '#1a1d27', color: '#e2e8f0', border: '1px solid #ef4444' },
        duration: 5000,
      });
    } finally {
      setLoading(false);
    }
  }, [drawnPolygon, regionName]);

  const handleRunSimilarity = useCallback(async () => {
    if (!drawnPolygon || !currentBounds) return;

    setSimilarityLoading(true);
    setSimilarityResult(null);
    setSimilarityStatus('pending');

    try {
      const { task_id } = await analyzeSimilarity(drawnPolygon, currentBounds, setSimilarityStatus);
      const result = await pollSimilarityResult(task_id, setSimilarityStatus);

      setSimilarityResult(result.result_json);
      setSimilarityStatus('completed');
      
      toast.success('Similarity Search complete!', {
        style: { background: '#1a1d27', color: '#e2e8f0', border: '1px solid #2a2d3a' },
        iconTheme: { primary: '#c084fc', secondary: '#0f1117' },
      });
    } catch (err) {
      console.error(err);
      setSimilarityStatus('failed');
      const message = extractErrorMessage(err);
      toast.error(message, {
        style: { background: '#1a1d27', color: '#e2e8f0', border: '1px solid #ef4444' },
      });
    } finally {
      setSimilarityLoading(false);
    }
  }, [drawnPolygon, currentBounds]);

  return (
    <div
      className="flex h-screen w-screen overflow-hidden"
      style={{ background: '#0f1117' }}
    >
      <Toaster position="top-center" />

      <Sidebar
        regionName={regionName}
        onRegionNameChange={setRegionName}
        onActivateDraw={handleActivateDraw}
        onRunAnalysis={handleRunAnalysis}
        hasPolygon={!!drawnPolygon}
        loading={loading}
        taskStatus={taskStatus}
        analysisResult={analysisResult}
        drawActive={drawActive}
        onLocationResult={handleLocationResult}
        onRunSimilarity={handleRunSimilarity}
        similarityLoading={similarityLoading}
        similarityStatus={similarityStatus}
      />

      <div className="flex-1 relative min-w-0">
        <MapPanel
          onPolygonDrawn={handlePolygonDrawn}
          drawActive={drawActive}
          analysisResult={analysisResult}
          similarityResult={similarityResult}
          flyToLocation={flyToLocation}
          onBoundsChange={setCurrentBounds}
        />
      </div>

      <div style={{ width: '350px', flexShrink: 0 }}>
        <ChartsPanel analysisResult={analysisResult} />
      </div>
    </div>
  );
}
