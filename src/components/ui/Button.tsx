import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { Link, type LinkProps } from 'react-router-dom';
import { Spinner } from './Spinner';

type Variant = 'primary' | 'secondary' | 'ghost' | 'accent' | 'danger';
type Size = 'sm' | 'md' | 'lg';

interface CommonProps { variant?: Variant; size?: Size; block?: boolean; icon?: ReactNode; className?: string }

const cls = ({ variant = 'primary', size = 'md', block, className }: CommonProps) =>
  ['btn', `btn-${variant}`, `btn-${size}`, block && 'btn-block', className].filter(Boolean).join(' ');

export const Button = forwardRef<HTMLButtonElement, CommonProps & ButtonHTMLAttributes<HTMLButtonElement> & { loading?: boolean }>(
  ({ variant, size, block, icon, className, loading, children, disabled, type = 'button', ...rest }, ref) => (
    <button ref={ref} type={type} className={cls({ variant, size, block, className })} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <Spinner size={18} /> : icon}
      {children && <span>{children}</span>}
    </button>
  ),
);
Button.displayName = 'Button';

export function ButtonLink({ variant, size, block, icon, className, children, ...rest }: CommonProps & LinkProps) {
  return (
    <Link className={cls({ variant, size, block, className })} {...rest}>
      {icon}
      <span>{children}</span>
    </Link>
  );
}
