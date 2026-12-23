const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const library = fs.readFileSync(
  path.join(root, 'src', 'views', 'library.vue'),
  'utf8'
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(
  !library.includes("import VueSlider from 'vue-slider-component';") &&
    !library.includes("import '@/assets/css/slider.css';") &&
    !library.includes('<VueSlider') &&
    library.includes('ref="flowProgressTrack"') &&
    library.includes('role="slider"') &&
    library.includes('@pointerdown.stop.prevent="beginProgressPointerDrag"') &&
    library.includes('class="flow-progress-rail"') &&
    library.includes('class="flow-progress-thumb"'),
  'The fixed footer progress slider must be a standalone pointer-driven control without the conflicting VueSlider component'
);

assert(
  library.includes('progressIndexFromClientX(clientX)') &&
    library.includes('beginProgressPointerDrag(event)') &&
    library.includes('updateProgressFromPointerEvent(event)') &&
    library.includes('endProgressPointerDrag(event)') &&
    library.includes('onProgressKeydown(event)') &&
    library.includes('requestProgressIndex(index, shouldQueueLoad = false)'),
  'Progress dragging must convert pointer and keyboard input into a Cover Flow target index'
);

assert(
  library.includes('ensureLikedSongDetailsForIndex(targetIndex)') &&
    library.includes('waitForLikedSongDetailsIdle()') &&
    library.includes('scheduleDeferredProgressSeek(targetIndex)') &&
    library.includes('runDeferredProgressSeek(token)') &&
    library.includes('cancelDeferredProgressSeek()') &&
    library.includes('loadNextLikedSongDetailsBatch()') &&
    library.includes(".dispatch('fetchMoreLikedSongsWithDetails')") &&
    library.includes('this.scheduleDeferredProgressSeek(index)') &&
    library.includes('targetIndex < this.flowItems.length') &&
    library.includes('if (this.progressDragPendingIndex !== null)') &&
    library.includes('this.cancelDeferredProgressSeek();') &&
    library.includes('this.progressDragTargetIndex = this.centerIndex') &&
    library.includes('this.progressDragTargetIndex = nextIndex') &&
    !library.includes(
      'const loadedTailIndex = Math.max(this.flowItems.length - 1, 0);'
    ) &&
    !library.includes('this.setProgressIndex(loadedTailIndex);'),
  'Dragging past the loaded red-heart batch must defer batch loading without jumping the visible Cover Flow to the loaded tail'
);

assert(
  /\.flow-fixed-footer\s*{[\s\S]*pointer-events:\s*auto;/.test(library) &&
    /\.flow-fixed-footer\s*{[\s\S]*-webkit-app-region:\s*no-drag;/.test(
      library
    ) &&
    /\.flow-fixed-copy\s*{[\s\S]*pointer-events:\s*none;/.test(library) &&
    /\.flow-progress-row\s*{[\s\S]*pointer-events:\s*auto;/.test(library) &&
    /\.flow-progress-row\s*{[\s\S]*-webkit-app-region:\s*no-drag;/.test(
      library
    ) &&
    /\.flow-progress-track\s*{[\s\S]*cursor:\s*grab;/.test(library) &&
    /\.flow-progress-track\s*{[\s\S]*touch-action:\s*none;/.test(library) &&
    /\.flow-progress-track\s*{[\s\S]*\[aria-disabled='true'\]/.test(library) &&
    /\.flow-progress-rail\s*{[\s\S]*position:\s*absolute;[\s\S]*height:\s*2px;/.test(
      library
    ) &&
    /\.flow-progress-thumb\s*{[\s\S]*position:\s*absolute;[\s\S]*width:\s*10px;/.test(
      library
    ),
  'Only the progress controls should receive footer pointer events, with minimal standalone styling'
);

assert(
    library.includes('class="library-sidebar-reveal"') &&
    library.includes('class="sidebar-top-controls"') &&
    library.includes('class="sidebar-reveal-trigger"') &&
    library.includes('class="sidebar-workspace-action"') &&
    library.includes('class="library-sidebar-panel"') &&
    library.includes('class="sidebar-primary-nav"') &&
    library.includes('class="sidebar-group sidebar-group-one"') &&
    library.includes('class="sidebar-group sidebar-group-two"') &&
    library.includes('class="sidebar-nav-item"') &&
    library.includes('class="sidebar-settings-item"') &&
    library.includes('@mouseenter="openLibrarySidebar"') &&
    library.includes('@mouseleave="closeLibrarySidebar"') &&
    library.includes('@click="toggleLibrarySidebar"') &&
    library.includes('@click="selectFlowType(option.type)"') &&
    library.includes("@click.stop=\"stepToAdjacentCover(-1, 'click')\"") &&
    library.includes("@click.stop=\"stepToAdjacentCover(1, 'click')\"") &&
    library.includes('@click.stop="playCoverList(centerItem)"') &&
    /\.library-sidebar-reveal\s*{[\s\S]*z-index:\s*1000;[\s\S]*pointer-events:\s*auto;/.test(
      library
    ) &&
    /&\.is-open\s*{[\s\S]*width:\s*var\(--sidebar-panel-width\);/.test(
      library
    ) &&
    /\.sidebar-reveal-trigger,\s*[\r\n]+\.sidebar-workspace-action\s*{[\s\S]*width:\s*var\(--sidebar-trigger-size\);[\s\S]*height:\s*var\(--sidebar-trigger-size\);/.test(
      library
    ) &&
    /\.sidebar-reveal-icon\s*{[\s\S]*width:\s*24px;[\s\S]*height:\s*24px;/.test(
      library
    ) &&
    /\.library-sidebar-panel\s*{[\s\S]*width:\s*0;[\s\S]*pointer-events:\s*none;/.test(
      library
    ) &&
    /\.library-sidebar-reveal\.is-open \.library-sidebar-panel\s*{[\s\S]*width:\s*var\(--sidebar-panel-width\);[\s\S]*pointer-events:\s*auto;/.test(
      library
    ) &&
    /\.sidebar-panel-inner\s*{[\s\S]*padding:\s*68px 12px 12px;/.test(
      library
    ) &&
    /\.library-sidebar-reveal\.is-open \+ \.cover-stage\s*{[\s\S]*margin-left:\s*0;/.test(
      library
    ) &&
    library.includes(':aria-current="flowType === option.type ?') &&
    /\.coverflow\s*{[\s\S]*z-index:\s*3;/.test(library),
  'The library sidebar reveal must replicate the full sidebar shell, controls, and grouped content without resizing the Cover Flow workspace'
);

console.log('Library Cover Flow progress drag check passed.');
