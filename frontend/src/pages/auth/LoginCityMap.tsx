import { useId } from 'react';

/** Continuous streets across the canvas, with the junctions in the visible margins. */
export function LoginCityMap() {
  const avenues = useId();
  return <svg className="auth-city-map" aria-hidden="true" viewBox="0 0 1672 860"
    preserveAspectRatio="xMidYMid slice" fill="none" stroke="currentColor" strokeLinejoin="round">
    <defs>
      <path id={avenues} d="M-60 173 126 105Q165 90 209 68L417-27
        M-21-38 119 104Q136 121 129 147L94 261Q87 285 58 308L-30 378
        M-24 260 83 295Q126 306 173 372L281 466
        M-20 437 126 550Q154 567 212 564L418 554
        M25 894 107 657 139 553 185 448 249 406
        M-50 790 144 742Q201 727 244 743L435 810Q478 825 536 813L744 769
        M1027-22 1263 82 1447 42Q1502 29 1565 84L1714 20
        M1625-38 1588 112 1547 219Q1522 277 1537 313L1573 394
        M1339 327 1503 388Q1558 404 1604 367L1700 294
        M1710 453 1598 463Q1558 469 1528 516L1465 619Q1448 647 1407 675L1273 767 1174 887
        M1679 769 1590 711Q1552 687 1518 700L1392 744 1320 853"/>
    </defs>
    <g className="login-side-streets">
      <path d="m15 0 68 78 40 24 M96-12l72 90 M156-10l50 70 M-5 70l61 66
        M34 141l32 86 41 15 M135 146l100 25 56-40 M101 246l74 31 43-117
        M4 244l23-68 48-15 M-3 321l45 53 65-51 M52 377l-38 67
        M96 349l62 68-70 106 M164 422l40 13 M-9 526l57-39
        M44 482l-57 77 M46 491l33 67-54 99-54 12 M99 654l-75-21
        M141 566l85 86-17 76 M182 610l67-54 M-5 696l76 32
        M76 758l58 66 98-86 M137 826l-19 54 M250 756l-33 73 78 53
        M330 772l39-88 93-34 M398 801l-21 78 M489 813l-22-98
        M572 806l42 65 M664 790l-29-64 62-51 M820 856l55-84 87-25 72 71
        M920 817l69 59 M1054 777l85 46 54-65 M1214 830l-69-50
        M1230 30l-60 59-104 30 M1322 70l51 103 101-45 45 91
        M1436-16l21 56 M1513 51l-24 74 67 34 M1626 69l66 94
        M1573 148l70 41 63-17 M1541 231l83 45 70-61 M1531 303l59-28
        M1662 324l-34-51 M1479 382l17-80-56-54 M1603 368l38 90
        M1570 399l-22 81 M1432 434l95 81 M1464 619l84 50 40-59-93-48
        M1552 592l75-103 62 21 M1588 610l96 39 M1548 669l-30 31
        M1456 722l47 90 80-38 49 72 M1628 740l-45 34 M1431 744l-43 105"/>
    </g>
    <g className="login-avenues">
      <use href={`#${avenues}`} strokeWidth="13"/>
      <use href={`#${avenues}`} stroke="var(--login-road-fill)" strokeWidth="11"/>
    </g>
    {[[139,553,23],[1588,112,14],[1531,393,16]].map(([cx,cy,r]) =>
      <g key={cx} fill="var(--login-road-fill)">
        <circle cx={cx} cy={cy} r={r+6}/><circle cx={cx} cy={cy} r={r} fill="var(--login-island-fill)"/>
      </g>)}
  </svg>;
}
