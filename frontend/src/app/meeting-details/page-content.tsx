"use client";
import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Summary, SummaryResponse } from '@/types';
import { useSidebar } from '@/components/Sidebar/SidebarProvider';
import Analytics from '@/lib/analytics';
import { TranscriptPanel } from '@/components/MeetingDetails/TranscriptPanel';
import { SummaryPanel } from '@/components/MeetingDetails/SummaryPanel';
import mermaid from 'mermaid';


// Custom hooks
import { useMeetingData } from '@/hooks/meeting-details/useMeetingData';
import { useSummaryGeneration } from '@/hooks/meeting-details/useSummaryGeneration';
import { useModelConfiguration } from '@/hooks/meeting-details/useModelConfiguration';
import { useTemplates } from '@/hooks/meeting-details/useTemplates';
import { useCopyOperations } from '@/hooks/meeting-details/useCopyOperations';
import { useMeetingOperations } from '@/hooks/meeting-details/useMeetingOperations';

// 🎨 Enhanced Soft Pastel Colorful Palette CSS
const mermaidStyles = `
  .mermaid-container svg {
    max-width: 100% !important;
    height: auto !important;
    background-color: transparent !important;
  }
  .mermaid-container .node text, 
  .mermaid-container .mindmap-node text {
    fill: #334155 !important; /* Soft Slate Dark */
    font-weight: 600 !important;
    font-size: 14px !important;
    font-family: 'Inter', system-ui, sans-serif !important;
  }
  /* Soft Pastel Colors for different levels */
  .mermaid-container .node rect {
    stroke-width: 2px !important;
  }
  /* Root Node */
  .mermaid-container .section-root rect {
    fill: #E0F2FE !important; /* Pastel Blue */
    stroke: #7DD3FC !important;
  }
  /* Branch Nodes - Mermaid automatically cycles, but we can nudge them */
  .mermaid-container .node:nth-child(4n+1) rect { fill: #F0FDF4 !important; stroke: #86EFAC !important; } /* Pastel Green */
  .mermaid-container .node:nth-child(4n+2) rect { fill: #FFF7ED !important; stroke: #FDBA74 !important; } /* Pastel Orange */
  .mermaid-container .node:nth-child(4n+3) rect { fill: #FAF5FF !important; stroke: #D8B4FE !important; } /* Pastel Purple */
  .mermaid-container .node:nth-child(4n+4) rect { fill: #FFF1F2 !important; stroke: #FDA4AF !important; } /* Pastel Rose */

  .mermaid-container .mindmap-path {
    stroke: #CBD5E1 !important;
    stroke-width: 2px !important;
  }
`;

export default function PageContent({
  meeting,
  summaryData,
  shouldAutoGenerate = false,
  onAutoGenerateComplete,
  onMeetingUpdated
}: {
  meeting: any;
  summaryData: Summary | null;
  shouldAutoGenerate?: boolean;
  onAutoGenerateComplete?: () => void;
  onMeetingUpdated?: () => Promise<void>;
}) {
  // State
  const [customPrompt, setCustomPrompt] = useState<string>('');
  const [isRecording] = useState(false);
  const [summaryResponse] = useState<SummaryResponse | null>(null);

  const { serverAddress } = useSidebar();

  // Hooks
  const meetingData = useMeetingData({ meeting, summaryData, onMeetingUpdated });
  const modelConfig = useModelConfiguration({ serverAddress });
  const templates = useTemplates();

  const summaryGeneration = useSummaryGeneration({
    meeting,
    transcripts: meetingData.transcripts,
    modelConfig: modelConfig.modelConfig,
    isModelConfigLoading: modelConfig.isLoading,
    selectedTemplate: templates.selectedTemplate,
    onMeetingUpdated,
    updateMeetingTitle: meetingData.updateMeetingTitle,
    setAiSummary: meetingData.setAiSummary,
  });

  const { handleGenerateMindMap, mindMapCode, isGeneratingMindMap } = summaryGeneration;

  const copyOperations = useCopyOperations({
    meeting,
    transcripts: meetingData.transcripts,
    meetingTitle: meetingData.meetingTitle,
    aiSummary: meetingData.aiSummary,
    blockNoteSummaryRef: meetingData.blockNoteSummaryRef,
  });

  const meetingOperations = useMeetingOperations({ meeting });

  // Mermaid Render Logic
  useEffect(() => {
    const renderMindMap = async () => {
      if (mindMapCode) {
        try {
          mermaid.initialize({
            startOnLoad: false,
            theme: 'base', // Using base to allow custom pastel colors
            themeVariables: {
              primaryColor: '#F8FAFC',
              edgeColor: '#94A3B8',
              fontFamily: 'Inter',
            },
            securityLevel: 'loose',
            mindmap: { useMaxWidth: true }
          });

          const element = document.getElementById(`mermaid-${mindMapCode.length}`);
          if (element) {
            element.removeAttribute('data-processed');
            element.innerHTML = `mindmap\n${mindMapCode.replace('mindmap', '').trim()}`;
            await mermaid.run({ nodes: [element] });
          }
        } catch (err) {
          console.error('Mermaid render error:', err);
        }
      }
    };
    renderMindMap();
  }, [mindMapCode]);

  useEffect(() => {
    Analytics.trackPageView('meeting_details');
  }, []);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex flex-col h-screen bg-gray-50"
    >
      <style>{mermaidStyles}</style>

      <div className="flex flex-1 overflow-hidden relative">
        <TranscriptPanel
          transcripts={meetingData.transcripts}
          customPrompt={customPrompt}
          onPromptChange={setCustomPrompt}
          onCopyTranscript={copyOperations.handleCopyTranscript}
          onOpenMeetingFolder={meetingOperations.handleOpenMeetingFolder}
          isRecording={isRecording}
        />

        <div className="flex-1 flex flex-col overflow-hidden relative">
          <SummaryPanel
            meeting={meeting}
            meetingTitle={meetingData.meetingTitle}
            onTitleChange={meetingData.handleTitleChange}
            isEditingTitle={meetingData.isEditingTitle}
            onStartEditTitle={() => meetingData.setIsEditingTitle(true)}
            onFinishEditTitle={() => meetingData.setIsEditingTitle(false)}
            isTitleDirty={meetingData.isTitleDirty}
            summaryRef={meetingData.blockNoteSummaryRef}
            isSaving={meetingData.isSaving}
            onSaveAll={meetingData.saveAllChanges}
            onCopySummary={copyOperations.handleCopySummary}
            onOpenFolder={meetingOperations.handleOpenMeetingFolder}
            aiSummary={meetingData.aiSummary}
            summaryStatus={summaryGeneration.summaryStatus}
            transcripts={meetingData.transcripts}
            modelConfig={modelConfig.modelConfig}
            setModelConfig={modelConfig.setModelConfig}
            onSaveModelConfig={modelConfig.handleSaveModelConfig}
            onGenerateSummary={summaryGeneration.handleGenerateSummary}
            customPrompt={customPrompt}
            summaryResponse={summaryResponse}
            onSaveSummary={meetingData.handleSaveSummary}
            onSummaryChange={meetingData.handleSummaryChange}
            onDirtyChange={meetingData.setIsSummaryDirty}
            summaryError={summaryGeneration.summaryError}
            onRegenerateSummary={summaryGeneration.handleRegenerateSummary}
            getSummaryStatusMessage={summaryGeneration.getSummaryStatusMessage}
            availableTemplates={templates.availableTemplates}
            selectedTemplate={templates.selectedTemplate}
            onTemplateSelect={templates.handleTemplateSelection}
            isModelConfigLoading={modelConfig.isLoading}
          />

          {/* 🪄 Float Button - Changed to English */}
          {meetingData.aiSummary && (
            <div className="absolute bottom-20 right-6 z-10">
              <button
                onClick={() => handleGenerateMindMap(typeof meetingData.aiSummary === 'string' ? meetingData.aiSummary : JSON.stringify(meetingData.aiSummary))}
                disabled={isGeneratingMindMap}
                className="flex items-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full shadow-2xl transition-all active:scale-95 disabled:opacity-50 font-medium"
              >
                {isGeneratingMindMap ? "Drawing Mindmap..." : "🪄 Generate Mindmap"}
              </button>
            </div>
          )}

          {/* Mindmap Panel - Changed to English */}
          <AnimatePresence>
            {mindMapCode && (
              <motion.div
                initial={{ opacity: 0, y: 50 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 50 }}
                className="mx-6 mb-6 p-5 bg-white rounded-2xl border border-slate-200 shadow-2xl overflow-hidden"
              >
                <div className="flex justify-between items-center mb-4 border-b border-slate-50 pb-3">
                  <h4 className="text-md font-bold text-slate-800 flex items-center gap-2">
                    <span className="p-1.5 bg-indigo-50 text-indigo-600 rounded-lg">📊</span>
                    Meeting Structure Visualization
                  </h4>
                  <button
                    onClick={() => handleGenerateMindMap('')}
                    className="p-2 hover:bg-rose-50 text-slate-400 hover:text-rose-500 rounded-full transition-colors"
                    title="Close Mindmap"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
                  </button>
                </div>

                <div className="bg-slate-50/50 rounded-xl border border-slate-100 overflow-auto">
                  <div
                    id={`mermaid-${mindMapCode.length}`}
                    key={`mermaid-key-${mindMapCode.length}`}
                    className="mermaid-container flex justify-center py-6 min-h-[400px]"
                  >
                    Preparing visualization...
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}