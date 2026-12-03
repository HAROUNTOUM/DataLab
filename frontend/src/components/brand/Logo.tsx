/** The DataLab mark (drawn from the supplied logo) and wordmark. The mark takes the colour of its text. */
export function LogoMark({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 118 108" className={className} fill="currentColor" role="img" aria-label="DataLab" xmlns="http://www.w3.org/2000/svg">
      <path d="M114.21,106.43H24.83c-1.79,0-3.24-1.45-3.24-3.24s1.45-3.24,3.24-3.24h89.38c1.79,0,3.24,1.45,3.24,3.24s-1.45,3.24-3.24,3.24Z" />
      <path d="M46.32,106.43c-1.79.02-3.26-1.42-3.28-3.21s1.42-3.26,3.21-3.28h0c.65,0,64.73-1.84,64.73-41.68s-39.4-40.99-41.08-41.02c-1.79-.02-3.23-1.48-3.22-3.27.02-1.79,1.48-3.23,3.27-3.22h.06c.47,0,47.46,1.33,47.46,47.51s-70.38,48.15-71.08,48.17h-.07Z" />
      <path d="M57.16,6.49c3.24,0,5.87,2.63,5.87,5.87v38.77c0,3.24-2.63,5.87-5.87,5.87s-5.87-2.63-5.87-5.87V12.36c0-3.24,2.63-5.87,5.88-5.87M57.16,0c-6.82.02-12.34,5.54-12.36,12.36v38.77c0,6.83,5.54,12.36,12.36,12.36s12.36-5.54,12.36-12.36h0V12.36c-.02-6.82-5.54-12.34-12.36-12.36Z" />
      <rect x="14.7" y="14.19" width="10.65" height="10.65" rx="1.55" />
      <rect x="25.35" y="3.09" width="7.28" height="7.28" rx="1.55" />
      <rect x="31.28" y="24.84" width="5.55" height="5.55" rx="1.55" />
      <rect x="23.1" y="31.89" width="9.53" height="9.53" rx="1.55" />
      <path fillRule="evenodd" d="M43.05,66.08h3.85c.28,0,.51.23.51.51v20.09c0,.28-.23.51-.51.51h-3.85c-.28,0-.51-.23-.51-.51v-20.09c0-.28.23-.51.51-.51ZM51.17,75.83h3.85c.28,0,.51.23.51.51v10.34c0,.28-.23.51-.51.51h-3.85c-.28,0-.51-.23-.51-.51v-10.34c0-.28.23-.51.51-.51ZM67.42,72.58h3.85c.28,0,.51.23.51.51v13.59c0,.28-.23.51-.51.51h-3.85c-.28,0-.51-.23-.51-.51v-13.59c0-.28.23-.51.51-.51ZM59.3,69.33h3.85c.28,0,.51.23.51.51v16.84c0,.28-.23.51-.51.51h-3.85c-.28,0-.51-.23-.51-.51v-16.84c0-.28.23-.51.51-.51ZM41.43,88.83h31.46c.28,0,.51.23.51.51v2.22c0,.28-.23.51-.51.51h-31.46c-.28,0-.51-.23-.51-.51v-2.22c0-.28.23-.51.51-.51Z" />
    </svg>
  );
}

/** The mark on its dark chip (so it reads on white and on dark), then the DataLab name in the page's text colour. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className="grid size-8 place-items-center rounded-lg bg-logo-bg">
        <LogoMark className="h-5 w-auto text-logo-fg" />
      </span>
      <span className="text-lg leading-none tracking-tight text-text">
        <span className="font-semibold">Data</span><span className="font-medium tracking-[0.03em]">Lab</span>
      </span>
    </span>
  );
}
