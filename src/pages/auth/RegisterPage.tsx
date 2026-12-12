import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { Info, UserPlus } from 'lucide-react';
import { AuthLayout } from './AuthLayout';
import { PasswordInput } from './PasswordInput';
import { Field } from '../../components/ui/Field';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/States';
import { useI18n } from '../../i18n/I18nContext';
import { useAuth } from '../../context/AuthContext';
import { IS_DEMO_MODE } from '../../api/config';
import { ApiError } from '../../api/http';
import { hasErrors, isValidContact } from '../../utils/validation';
import type { UserRole } from '../../types';

const ROLES: UserRole[] = ['parent', 'teacher', 'chw'];

export function RegisterPage() {
  const { t } = useI18n();
  const { user, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: '', contact: '', role: 'parent' as UserRole, password: '', confirm: '' });
  const [errors, setErrors] = useState<Partial<Record<keyof typeof form, string>>>({});
  const [formError, setFormError] = useState('');
  const [loading, setLoading] = useState(false);

  if (user) return <Navigate to="/app" replace />;

  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) => setForm((f) => ({ ...f, [k]: v }));

  const onSubmit = async (ev: FormEvent) => {
    ev.preventDefault();
    setFormError('');
    const e = {
      name: !form.name.trim() ? t('error.required') : form.name.trim().length < 2 ? t('error.nameShort') : undefined,
      contact: !form.contact.trim() ? t('error.required') : !isValidContact(form.contact) ? t('error.contact') : undefined,
      password: !form.password ? t('error.required') : form.password.length < 6 ? t('error.passwordShort') : undefined,
      confirm: !form.confirm ? t('error.required') : form.confirm !== form.password ? t('error.passwordMismatch') : undefined,
    };
    setErrors(e);
    if (hasErrors(e)) return;
    setLoading(true);
    try {
      await register({ name: form.name.trim(), contact: form.contact.trim(), role: form.role, password: form.password });
      navigate('/app/children', { replace: true });
    } catch (err) {
      setFormError(err instanceof ApiError && err.code === 'network' ? t('error.network') : t('error.generic'));
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
      <h1>{t('auth.registerTitle')}</h1>
      <p className="auth-sub">{t('auth.registerSubtitle')}</p>
      {IS_DEMO_MODE && <Alert kind="info" icon={<Info size={18} />}>{t('auth.demoHint')}</Alert>}
      {formError && <Alert kind="error">{formError}</Alert>}
      <form onSubmit={onSubmit} noValidate className="form-stack">
        <Field label={t('auth.name')} error={errors.name}>
          <input className="input" autoComplete="name" value={form.name} onChange={(e) => set('name', e.target.value)} />
        </Field>
        <Field label={t('auth.contact')} error={errors.contact}>
          <input className="input" inputMode="email" autoComplete="username" placeholder={t('auth.contactPlaceholder')} value={form.contact} onChange={(e) => set('contact', e.target.value)} />
        </Field>
        <fieldset className="field">
          <legend className="field-label">{t('auth.role')}</legend>
          <div className="choice-grid">
            {ROLES.map((r) => (
              <label key={r} className={`choice ${form.role === r ? 'selected' : ''}`}>
                <input type="radio" name="role" value={r} checked={form.role === r} onChange={() => set('role', r)} />
                <span>{t(`auth.role.${r}`)}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <Field label={t('auth.password')} error={errors.password}>
          <PasswordInput autoComplete="new-password" value={form.password} onChange={(e) => set('password', e.target.value)} />
        </Field>
        <Field label={t('auth.confirmPassword')} error={errors.confirm}>
          <PasswordInput autoComplete="new-password" value={form.confirm} onChange={(e) => set('confirm', e.target.value)} />
        </Field>
        <Button type="submit" size="lg" block loading={loading} icon={<UserPlus size={20} aria-hidden />}>
          {loading ? t('auth.registering') : t('auth.register')}
        </Button>
      </form>
      <p className="auth-switch">{t('auth.haveAccount')} <Link to="/login">{t('auth.loginLink')}</Link></p>
    </AuthLayout>
  );
}
