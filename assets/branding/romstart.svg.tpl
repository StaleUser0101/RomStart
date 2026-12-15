<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <title>RomStart</title>
  <defs>
    <linearGradient id="signal" x2="0.25" y2="1">
      <stop stop-color="{{ icon_main_end }}"/>
      <stop offset="1" stop-color="{{ icon_main }}"/>
    </linearGradient>
    <linearGradient id="shell" x2="0" y2="1">
      <stop stop-color="#ffffff"/>
      <stop offset="1" stop-color="#c3d0dc"/>
    </linearGradient>
    <path id="pad" d="M198 270H314C373 270 395 284 410 341L429 418C441 472 395 497 359 456L319 411H193L153 456C117 497 71 472 83 418L102 341C117 284 139 270 198 270Z"/>
  </defs>
  <rect x="12" y="25" width="488" height="374" rx="65" fill="#09121a"/>
  <rect x="32" y="45" width="448" height="334" rx="46" fill="#101921" stroke="url(#signal)" stroke-width="23"/>
  <path d="M43 119H469" stroke="{{ icon_main }}" stroke-width="12"/>
  <circle cx="83" cy="83" r="13" fill="{{ icon_red }}"/>
  <circle cx="128" cy="83" r="13" fill="{{ icon_orange }}"/>
  <circle cx="173" cy="83" r="13" fill="{{ icon_main }}"/>
  <path d="M109 165L163 208L109 251M211 237H291" stroke="url(#signal)" stroke-width="30" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
  <g xmlns:xlink="http://www.w3.org/1999/xlink">
    <use xlink:href="#pad" y="9" stroke="#09121a" stroke-width="28"/>
    <use xlink:href="#pad" stroke="#09121a" stroke-width="18" fill="url(#shell)"/>
  </g>
  <path d="M138 346H202M170 314V378" stroke="#101921" stroke-width="27" stroke-linecap="round"/>
  <rect x="232" y="346" width="48" height="15" rx="7.5" fill="#596774"/>
  <g stroke="#101921" stroke-width="8">
    <circle cx="321" cy="362" r="21" fill="{{ icon_main }}"/>
    <circle cx="368" cy="325" r="21" fill="{{ icon_mark }}"/>
  </g>
</svg>
