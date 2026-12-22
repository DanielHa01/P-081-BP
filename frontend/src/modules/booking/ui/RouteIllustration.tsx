import { useRef, useState } from 'react';
import { RadarVehicle } from './RadarVehicle';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { useMapStage } from './map-stage';

const primaryPath = 'M352 298c28 75 64 105 98 143s58 78 80 145';
const alternativePath = 'M352 298c-74 49-83 130-27 186s134 45 205 102';

export function RouteIllustration({ route = false, scanning = false, planner = false, pickup, dropoff, stageMap }: {
  route?: boolean;
  scanning?: boolean;
  planner?: boolean;
  pickup?: string;
  dropoff?: string;
  stageMap?: boolean;
}) {
  const illustration = useRef<HTMLElement>(null);
  useMapStage(illustration);
  const [zoom, setZoom] = useState(1);
  const [alternative, setAlternative] = useState(false);
  return <section ref={illustration} className="route-art" data-map-pane={stageMap || undefined} data-planner={planner || undefined} aria-label="Bản đồ hành trình minh họa">
    <div className="route-art-canvas" style={{ transform: `scale(${zoom})` }}>
      <svg viewBox="0 0 1000 820" preserveAspectRatio="none" aria-hidden="true">
        <path className="route-water" d="M800-30c-34 164-41 270 8 385s42 230-29 485h243V-30Z" />
        <path className="route-roads" d="M-50 173c156 29 265 3 373 60s231 75 374 17 226-54 356-16M133-30c18 151 45 256 103 356s64 205 15 317-54 155-58 211M507-30c-65 130-65 243-7 335s103 171 80 304-17 175-3 241M-20 80c147 31 215 9 322-22s217-10 294 47 152 73 249 46M-20 356c121-35 230-48 333-9s197 21 296-33 185-57 275-16M-20 544c131 18 230-26 318-60s182-22 262 32 171 68 271 40M-20 729c150-67 277-54 386-3s225 47 346-13 208-48 319-5M40-20c39 119 35 220-3 310s-19 190 54 268 73 178 40 292M346-20c-31 110-10 218 41 303s47 184-7 287-55 190-7 280M680-20c-39 104-32 201 15 291s60 192 17 307-34 192-4 272M907-20c-37 113-39 211-3 293s42 191 3 282-43 191-12 295" />
        <path className="route-local-roads" d="M69 259c89 17 155-7 221-43M277 131c45 73 79 126 146 150M295 393c81 23 136 3 204-35M152 622c71-28 142-41 213-7M491 686c76-30 141-27 208 5M585 190c68 30 125 28 192 4M682 413c78-25 139-14 207 23" />
        {route && <g transform={planner ? 'translate(-18 0)' : undefined}>
          {planner && <path className="route-preview-alternate" d={alternative ? primaryPath : alternativePath} />}
          <path className="route-preview-halo" d={alternative && planner ? alternativePath : primaryPath} />
          <path className="route-preview-line" d={alternative && planner ? alternativePath : primaryPath} />
        </g>}
      </svg>
      <span className="route-area route-area-west">ĐỐNG ĐA</span>
      <span className="route-area route-area-east">HOÀN KIẾM</span>
      <span className="route-area route-area-south">HAI BÀ TRƯNG</span>
      {pickup && <span className="route-pin route-pin-start"><b><DesktopIcon name="pin" size={16} /></b>{pickup}</span>}
      {route && dropoff && <span className="route-pin route-pin-end"><b><DesktopIcon name="pin" size={16} /></b>{dropoff}</span>}
      {scanning && <div className="dispatch-radar" aria-hidden="true">
        <span /><span /><span />
        <RadarVehicle /><RadarVehicle /><RadarVehicle />
      </div>}
    </div>
    <span className="route-art-label">Bản đồ minh họa</span>
    {planner && route && <div className="route-art-alternatives" aria-label="Tuyến minh họa">
      <button type="button" className="button button-secondary" aria-pressed={!alternative} onClick={() => setAlternative(false)}>Tuyến chính mẫu</button>
      <button type="button" className="button button-secondary" aria-pressed={alternative} onClick={() => setAlternative(true)}>Tuyến thay thế mẫu</button>
    </div>}
    <div className="route-art-controls">
      <button className="button" type="button" aria-label="Phóng to bản đồ minh họa" disabled={zoom >= 1.5} onClick={() => setZoom(zoom + .25)}>+</button>
      <button className="button" type="button" aria-label="Thu nhỏ bản đồ minh họa" disabled={zoom <= 1} onClick={() => setZoom(zoom - .25)}>−</button>
      <button className="button" type="button" aria-label="Đặt lại bản đồ minh họa" disabled={zoom === 1} onClick={() => setZoom(1)}>⌂</button>
    </div>
  </section>;
}
