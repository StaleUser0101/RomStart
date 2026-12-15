<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <title>RomStart</title>
  <defs>
    <linearGradient id="screen" x2=".24" y2="1">
      <stop stop-color="#09180b"/>
      <stop offset="1" stop-color="#010b03"/>
    </linearGradient>
    <linearGradient id="frame" x2="0" y2="1">
      <stop stop-color="{{ icon_main_end }}"/>
      <stop offset=".05" stop-color="{{ icon_main }}"/>
      <stop offset="1" stop-color="{{ icon_main }}"/>
    </linearGradient>
    <linearGradient id="depth" x2=".12" y2="1">
      <stop stop-color="#000000" stop-opacity="0"/>
      <stop offset=".15" stop-color="#000000" stop-opacity=".13"/>
      <stop offset=".78" stop-color="#000000" stop-opacity=".2"/>
      <stop offset="1" stop-color="#000000" stop-opacity=".33"/>
    </linearGradient>
    <linearGradient id="keys" x2="0" y2="1">
      <stop stop-color="{{ icon_main_end }}"/>
      <stop offset=".23" stop-color="{{ icon_main }}"/>
      <stop offset="1" stop-color="{{ icon_main }}"/>
    </linearGradient>
    <linearGradient id="grip" x2="0" y2="1">
      <stop stop-color="{{ icon_main_end }}"/>
      <stop offset=".15" stop-color="{{ icon_main }}"/>
      <stop offset="1" stop-color="{{ icon_main }}"/>
    </linearGradient>
    <path id="window" d="M92 166C84.7 165.6 79.3 160.6 79.3 153V83.5C79.3 75 85 69.1 93.4 69.1H192.1C200.6 69.1 206.3 74.9 206.3 83.5V153C206.3 160.6 200.8 165.6 193.5 166L192.3 160.9C197.3 160.5 200.8 157.8 200.8 152.6V92.7Q200.8 89.5 197.5 89.5H88Q84.7 89.5 84.7 92.7V152.6C84.7 157.8 88.2 160.5 93.2 160.9Z"/>
    <path id="controller" d="M142.7 143H136.5C130.9 143 130.4 139.5 123.2 139.5C115.4 139.5 109.3 143.6 106.6 151.3C103.8 159.2 100.6 167.7 100.6 174.3C100.6 181.6 105.3 186.8 112.4 186.8C117.4 186.8 122.5 182.6 129.7 177.6Q132.1 175.8 135.2 175.8H150.2Q153.3 175.8 155.7 177.6C162.9 182.6 168 186.8 173 186.8C180.1 186.8 184.8 181.6 184.8 174.3C184.8 167.7 181.6 159.2 178.8 151.3C176.1 143.6 170 139.5 162.2 139.5C155 139.5 154.5 143 148.9 143Z"/>
  </defs>
  <g xmlns:xlink="http://www.w3.org/1999/xlink" transform="translate(256 256) scale(3.8) translate(-142.8 -129.4)">
    <path fill="url(#screen)" d="M82 85H204V152Q204 163 193 163H93Q82 163 82 152Z"/>
    <use xlink:href="#window" fill="url(#frame)"/>
    <use xlink:href="#window" fill="url(#depth)"/>
    <path d="M81 83Q81 71 94 71H191Q204.5 71 204.5 83" fill="none" stroke="{{ icon_main_end }}" stroke-width="1.1" opacity=".75"/>
    <g fill="url(#screen)">
      <circle cx="94.6" cy="79.8" r="3.75"/>
      <circle cx="106.7" cy="79.8" r="3.75"/>
      <circle cx="118.8" cy="79.8" r="3.75"/>
    </g>
    <path d="M103.2 103.6L118.3 113.3L103.2 123.1" fill="none" stroke="url(#keys)" stroke-width="5.4" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="124" y="120.6" width="19.4" height="5.4" rx="2.7" fill="url(#keys)"/>
    <g stroke-width="5.8" stroke-linejoin="round">
      <use xlink:href="#controller" fill="url(#screen)" stroke="url(#grip)"/>
      <use xlink:href="#controller" fill="none" stroke="url(#depth)"/>
    </g>
    <g fill="url(#keys)">
      <path d="M120.1 154Q120.1 150.9 123.2 150.9Q126.3 150.9 126.3 154V158H130.4Q133.5 158 133.5 161Q133.5 164 130.4 164H126.3V168.1Q126.3 171.2 123.2 171.2Q120.1 171.2 120.1 168.1V164H116Q112.9 164 112.9 161Q112.9 158 116 158H120.1Z"/>
      <circle cx="162.5" cy="153.8" r="3.55"/>
      <circle cx="155.3" cy="161" r="3.55"/>
      <circle cx="169.7" cy="161" r="3.55"/>
      <circle cx="162.5" cy="168.2" r="3.55"/>
    </g>
  </g>
</svg>
