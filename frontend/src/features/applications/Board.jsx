import { useId, useLayoutEffect, useRef, useState } from 'react';
import { LayoutGroup } from 'framer-motion';
import { LayoutTabs } from '../../components/ui/index.js';
import { narrowScreen, useMediaQuery } from '../../lib/useMediaQuery.js';
import { BoardColumn } from './BoardColumn.jsx';
import { canDrop, groupApplicationsByStatus, primaryStages, visibleStages } from './pipeline.js';

export function Board({ applications, statuses = primaryStages, transitions = {}, onAction, initialStage, stageFilter, displayOnly = false }) {
  const scope = useId();
  const board = useRef(null);
  const focusAfterMove = useRef(null);
  const narrow = useMediaQuery(narrowScreen);
  const [selected, setSelected] = useState(initialStage);
  const [dragging, setDragging] = useState(null);
  const stages = stageFilter ? [stageFilter] : visibleStages(applications, statuses);
  const grouped = groupApplicationsByStatus(applications, stages);
  const active = stages.includes(selected) ? selected : stages[0];
  const dragged = applications.find(({ id }) => id === dragging);

  useLayoutEffect(() => {
    if (focusAfterMove.current === null) return;
    const card = Array.from(board.current.querySelectorAll('[data-application-id]'))
      .find((element) => element.dataset.applicationId === focusAfterMove.current);
    if (card) {
      focusAfterMove.current = null;
      card.focus();
    }
  }, [active, applications]);

  function handleAction(type, application, target, input) {
    if (input === 'keyboard') {
      focusAfterMove.current = application.id;
      if (narrow) setSelected(target);
    }
    onAction(type, application, target);
  }

  function column(stage) {
    return (
      <BoardColumn
        stage={stage}
        applications={grouped[stage]}
        statuses={statuses}
        transitions={transitions}
        displayOnly={displayOnly}
        onAction={handleAction}
        onDrag={setDragging}
        dimmed={dragged && stage !== dragged.status && !canDrop(dragged.status, stage, transitions)}
        onDragOver={(event) => {
          if (dragged && canDrop(dragged.status, stage, transitions)) {
            event.preventDefault();
            event.dataTransfer.dropEffect = 'move';
          }
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(null);
          const application = applications.find(({ id }) => id === event.dataTransfer.getData('text/plain'));
          if (application && canDrop(application.status, stage, transitions)) onAction('move', application, stage);
        }}
      />
    );
  }

  return (
    <LayoutGroup id={scope}>
      <div ref={board} className="min-w-0">
      {narrow ? (
        <LayoutTabs
          aria-label="Application stages"
          value={active}
          onValueChange={setSelected}
          items={stages.map((stage) => ({ value: stage, label: stage, count: grouped[stage].length }))}
        >
          <div className="pt-3">{column(active)}</div>
        </LayoutTabs>
      ) : (
        <div className="relative grid snap-x snap-mandatory auto-cols-[17.5rem] grid-flow-col items-start gap-3 overflow-x-auto pb-4">
          {stages.map((stage) => <div key={stage} className="min-w-0 snap-start">{column(stage)}</div>)}
        </div>
      )}
      </div>
    </LayoutGroup>
  );
}
