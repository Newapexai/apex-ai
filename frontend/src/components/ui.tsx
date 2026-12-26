import { X } from 'lucide-react';
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ComponentProps, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

export const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(' ');

const TONES = {
  primary: 'bg-brass text-on-brass font-semibold hover:brightness-110 disabled:bg-raised disabled:text-faint',
  normal: 'border border-edge bg-raised hover:bg-hover disabled:text-faint',
  quiet: 'text-soft hover:bg-hover hover:text-ink disabled:text-faint',
  danger: 'border border-bad/60 text-bad hover:bg-bad/15',
};

export function Button({ tone = 'normal', busy, icon, children, className, ...rest }: ComponentProps<'button'> & { tone?: keyof typeof TONES; busy?: boolean; icon?: ReactNode }) {
  return (
    <button
      type="button"
      {...rest}
      disabled={rest.disabled || busy}
      aria-busy={busy || undefined}
      className={cx(
        'inline-flex min-h-8 items-center justify-center gap-1.5 rounded-md px-3 text-sm whitespace-nowrap transition-colors pointer-coarse:min-h-11',
        TONES[tone],
        busy && 'pulse',
        className,
      )}
    >
      {icon}
      {children}
    </button>
  );
}

export function IconButton({ label, children, className, active, ...rest }: ComponentProps<'button'> & { label: string; active?: boolean }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...rest}
      className={cx(
        'inline-flex size-8 shrink-0 items-center justify-center rounded-md transition-colors hover:bg-hover hover:text-ink disabled:opacity-40 pointer-coarse:size-11',
        active ? 'text-brass' : 'text-soft',
        className,
      )}
    >
      {children}
    </button>
  );
}

export function Segmented<V extends string>({ value, options, onChange, label, className }: { value: V; options: readonly (readonly [V, ReactNode])[]; onChange: (v: V) => void; label: string; className?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className={cx('inline-flex max-w-full overflow-x-auto rounded-md border border-line bg-ground p-0.5', className)}>
      {options.map(([key, text], i) => (
        <button
          key={key}
          type="button"
          role="radio"
          aria-checked={value === key}
          tabIndex={value === key ? 0 : -1}
          onClick={() => onChange(key)}
          onKeyDown={(e) => {
            const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
            if (!step) return;
            e.preventDefault();
            const next = (i + step + options.length) % options.length;
            onChange(options[next]![0]);
            (e.currentTarget.parentElement?.children[next] as HTMLElement).focus();
          }}
          className={cx(
            'min-h-6.5 flex-1 rounded-sm px-2.5 text-xs whitespace-nowrap transition-colors pointer-coarse:min-h-10 pointer-coarse:px-3.5',
            value === key ? 'bg-hover font-semibold text-ink' : 'text-soft hover:text-ink',
          )}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

export function Switch({ checked, onChange, label, help }: { checked: boolean; onChange: (v: boolean) => void; label: string; help?: ReactNode }) {
  const id = useId();
  return (
    <div className="flex items-start justify-between gap-4 py-2">
      <label htmlFor={id} className="cursor-pointer">
        <span className="block text-sm">{label}</span>
        {help && <span className="block text-xs text-soft">{help}</span>}
      </label>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className="-my-1 flex h-8 shrink-0 items-center rounded-full pointer-coarse:-my-2 pointer-coarse:h-11"
      >
        <span className={cx('relative h-5.5 w-10 rounded-full border transition-colors', checked ? 'border-brass bg-brass' : 'border-edge bg-ground')}>
          <span className={cx('absolute top-0.5 left-0.5 size-4 rounded-full transition-transform', checked ? 'translate-x-4.5 bg-on-brass' : 'bg-soft')} />
        </span>
      </button>
    </div>
  );
}

export function Field({ label, help, error, children, className }: { label: string; help?: ReactNode; error?: string | null; children: (props: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }) => ReactNode; className?: string }) {
  const id = useId();
  const note = error || help;
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1 block text-xs text-soft">
        {label}
      </label>
      {children({ id, 'aria-describedby': note ? `${id}-note` : undefined, 'aria-invalid': error ? true : undefined })}
      {note && (
        <p id={`${id}-note`} className={cx('mt-1 text-xs', error ? 'text-bad' : 'text-faint')}>
          {note}
        </p>
      )}
    </div>
  );
}

/** A dialog on a desktop, a sheet from the bottom edge on a phone. */
export function Dialog({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current!;
    const before = document.activeElement as HTMLElement | null;
    if (!d.open) d.showModal();
    return () => before?.focus?.();
  }, []);
  return createPortal(
    <dialog
      ref={ref}
      aria-labelledby={id}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      className={cx(
        'sheet m-0 max-h-[88dvh] w-full max-w-none overflow-hidden border border-edge bg-panel p-0 max-md:mt-auto max-md:rounded-t-lg md:m-auto md:rounded-lg',
        wide ? 'md:w-[46rem]' : 'md:w-[27rem]',
      )}
    >
      <div className="flex max-h-[88dvh] flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-line py-2 pr-2 pl-4">
          <h2 id={id} className="text-md">
            {title}
          </h2>
          <IconButton label="Close" onClick={onClose}>
            <X size={17} />
          </IconButton>
        </header>
        <div className="overflow-y-auto p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">{children}</div>
      </div>
    </dialog>,
    document.body,
  );
}

/** Asks before something is lost for good. */
export function useConfirm() {
  const [open, setOpen] = useState<{ title: string; text: string; action: string; run: () => void } | null>(null);
  const view = open && (
    <Dialog title={open.title} onClose={() => setOpen(null)}>
      <p className="text-sm text-soft">{open.text}</p>
      <div className="mt-5 flex justify-end gap-2">
        <Button onClick={() => setOpen(null)}>Keep it</Button>
        <Button
          tone="danger"
          onClick={() => {
            open.run();
            setOpen(null);
          }}
        >
          {open.action}
        </Button>
      </div>
    </Dialog>
  );
  return [setOpen, view] as const;
}

interface Toast {
  id: number;
  title: string;
  body?: string;
  link?: string;
  tone?: 'info' | 'bad';
}
const Toasts = createContext<(t: Omit<Toast, 'id'>) => void>(() => {});
export const useToast = () => useContext(Toasts);

export function ToastProvider({ children, onOpen }: { children: ReactNode; onOpen: (link: string) => void }) {
  const [list, setList] = useState<Toast[]>([]);
  const next = useRef(1);
  const close = useCallback((id: number) => setList((l) => l.filter((t) => t.id !== id)), []);
  const push = useCallback(
    (t: Omit<Toast, 'id'>) => {
      const id = next.current++;
      setList((l) => [...l.slice(-2), { ...t, id }]);
      window.setTimeout(() => close(id), t.tone === 'bad' ? 12000 : 7000);
    },
    [close],
  );
  return (
    <Toasts.Provider value={push}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed right-3 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] left-3 z-50 flex flex-col items-end gap-2 md:bottom-10 md:left-auto">
        {list.map((t) => (
          <div key={t.id} className={cx('sheet pointer-events-auto flex w-full max-w-sm items-start gap-2 rounded-lg border bg-raised py-2.5 pr-1.5 pl-3.5 shadow-lg shadow-black/40', t.tone === 'bad' ? 'border-bad/70' : 'border-edge')}>
            <div className="min-w-0 flex-1">
              {t.link ? (
                <button type="button" className="text-left text-sm font-semibold hover:text-brass" onClick={() => (close(t.id), onOpen(t.link!))}>
                  {t.title}
                </button>
              ) : (
                <p className="text-sm font-semibold">{t.title}</p>
              )}
              {t.body && <p className="text-xs break-words text-soft">{t.body}</p>}
            </div>
            <IconButton label="Dismiss" onClick={() => close(t.id)}>
              <X size={15} />
            </IconButton>
          </div>
        ))}
      </div>
    </Toasts.Provider>
  );
}
