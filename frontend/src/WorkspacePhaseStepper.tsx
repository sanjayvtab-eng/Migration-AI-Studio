import React from "react";
import { Check, Lock, ShieldCheck, Sparkles } from "lucide-react";

export interface WorkspacePhaseStepperProps {
  currentStage: number;
  setPage: (page: string) => void;
  phase1Active: boolean;
  phase1Completed: boolean;
  phase2Active: boolean;
  phase2Completed: boolean;
  phase2Locked: boolean;
  phase3Active: boolean;
  phase3Completed: boolean;
  phase3Locked: boolean;
  stageConfig: Record<number, { page: string; label: string; phase: number; phaseName: string }>;
  isDemoAccount?: boolean;
}

const PHASE_META: Record<number, { title: string; stages: number[]; defaultPage: string }> = {
  1: { title: "Connect & Discover", stages: [1, 2, 3, 4], defaultPage: "Projects" },
  2: { title: "Classify & Studio", stages: [5, 6, 7], defaultPage: "Inventory" },
  3: { title: "Deploy & Lifecycle", stages: [8, 9], defaultPage: "Deployments" },
};

export const WorkspacePhaseStepper: React.FC<WorkspacePhaseStepperProps> = ({
  currentStage,
  setPage,
  phase1Active,
  phase1Completed,
  phase2Active,
  phase2Completed,
  phase2Locked,
  phase3Active,
  phase3Completed,
  phase3Locked,
  stageConfig,
}) => {
  const activePhase = phase3Active ? 3 : phase2Active ? 2 : 1;
  const meta = PHASE_META[activePhase] || PHASE_META[1];

  const phases = [
    {
      num: 1,
      label: phase1Completed ? "Phase 1 Complete" : "Phase 1 In Progress",
      state: phase1Completed ? "complete" : phase1Active ? "active" : "pending",
      locked: false,
      onClick: () => setPage(phase1Completed ? "Discovery" : stageConfig[currentStage]?.page || "Projects"),
    },
    {
      num: 2,
      label: phase2Completed
        ? "Phase 2 Complete"
        : phase2Active
        ? "Phase 2 In Progress"
        : phase2Locked
        ? "Phase 2 Locked"
        : "Phase 2 Ready",
      state: phase2Completed ? "complete" : phase2Active ? "active" : phase2Locked ? "locked" : "ready",
      locked: phase2Locked,
      onClick: () => {
        if (phase2Locked) return;
        setPage(phase2Completed ? "Migration Workflow" : "Inventory");
      },
    },
    {
      num: 3,
      label: phase3Completed
        ? "Phase 3 Complete"
        : phase3Active
        ? "Phase 3 In Progress"
        : phase3Locked
        ? "Phase 3 Locked"
        : "Phase 3 Ready",
      state: phase3Completed ? "complete" : phase3Active ? "active" : phase3Locked ? "locked" : "ready",
      locked: phase3Locked,
      onClick: () => {
        if (phase3Locked) return;
        setPage("Deployments");
      },
    },
  ];

  return (
    <div className="wps-shell" role="navigation" aria-label="Migration Phases">
      {/* Top Row: Phase Indicator, Breadcrumb Pills & Governance Badges */}
      <div className="wps-top-row">
        <div className="wps-top-left">
          <span className="wps-phase-pill">
            <span className="wps-phase-dot" />
            PHASE {activePhase} OF 3
          </span>
          <h2 className="wps-phase-title">{meta.title}</h2>
          <div className="wps-phase-breadcrumbs">
            {phases.map((p, idx) => (
              <React.Fragment key={p.num}>
                {idx > 0 && <span className="wps-bc-arrow">→</span>}
                <button
                  type="button"
                  className={`wps-bc-pill ${p.state}`}
                  disabled={p.locked}
                  onClick={p.onClick}
                  title={p.locked ? `${p.label} — complete prior phase first` : `Jump to Phase ${p.num}`}
                >
                  {p.locked && <Lock size={10} />}
                  {p.label}
                </button>
              </React.Fragment>
            ))}
          </div>
        </div>

        <div className="wps-top-right">
          <span className="wps-gov-badge">
            <ShieldCheck size={13} /> Policy Governed
          </span>
          <span className="wps-rel-badge">
            <Sparkles size={13} /> Release 7 Prompt-Native
          </span>
        </div>
      </div>

      {/* Bottom Row: Centered Horizontal Stage Stepper */}
      <div className="wps-stages-row">
        {meta.stages.map((stageNum, idx) => {
          const cfg = stageConfig[stageNum];
          const isCompleted = stageNum < currentStage;
          const isActive = stageNum === currentStage;
          const stateClass = isCompleted ? "completed" : isActive ? "active" : "pending";
          const lineCompleted = idx > 0 && meta.stages[idx - 1] < currentStage;

          return (
            <React.Fragment key={stageNum}>
              {idx > 0 && (
                <div className={`wps-stage-connector ${lineCompleted ? "completed" : ""}`} />
              )}
              <button
                type="button"
                className={`wps-stage-card ${stateClass}`}
                onClick={() => cfg?.page && setPage(cfg.page)}
              >
                <span className={`wps-stage-circle ${stateClass}`}>
                  {isCompleted ? <Check size={14} strokeWidth={3} /> : stageNum}
                </span>
                <span className="wps-stage-text">
                  <span className="wps-stage-title">
                    Stage {stageNum}: {cfg?.label || `Stage ${stageNum}`}
                  </span>
                  <span className="wps-stage-sub">
                    {isCompleted ? "✓ Completed" : isActive ? "• Active Execution" : "Pending"}
                  </span>
                </span>
              </button>
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

export default WorkspacePhaseStepper;
