import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Info, LogIn } from 'lucide-react';
import { AuthLayout } from './AuthLayout';
import { PasswordInput } from './PasswordInput';
import { Field } from '../../components/ui/Field';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/States';
import { useI18n } from '../../i18n/I18nContext';
import { useAuth } from '../../context/AuthContext';
import { IS_DEMO_MODE } from '../../api/config';
import { ApiError } from '../../api/http';
import { hasErrors, isValidContact, isValidEmail } from '../../utils/validation';

export function LoginPage() {
  const { t } = useI18n();
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [contact, setContact] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<{ contact?: string; password?: string }>({});
  const [formError, setFormError] = useState('');
  const [loading, setLoading] = useState(false);

  const from = (location.state as { from?: string } | null)?.from ?? '/app';
  if (user) return <Navigate to={from} replace />;

  const validate = () => {
    const e = {
      contact: !contact.trim() ? t('error.required') : !(IS_DEMO_MODE ? isValidContact(contact) : isValidEmail(contact)) ? (IS_DEMO_MODE ? t('error.contact') : t('error.email')) : undefined,
      password: !password ? t('error.required') : IS_DEMO_MODE && password.length < 6 ? t('error.passwordShort') : undefined,
    };
    setErrors(e);
    return !hasErrors(e);
  };

  const onSubmit = async (ev: FormEvent) => {
    ev.preventDefault();
    setFormError('');
    if (!validate()) return;
    setLoading(true);
    try {
      await login({ contact: contact.trim(), password });
      navigate(from, { replace: true });
    } catch (err) {
      setFormError(err instanceof ApiError && err.code === 'network' ? t('error.network') : err instanceof ApiError && err.message ? err.message : t('error.generic'));
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
      <h1>{t('auth.loginTitle')}</h1>
      <p className="auth-sub">{t('auth.loginSubtitle')}</p>
      {IS_DEMO_MODE && <Alert kind="info" icon={<Info size={18} />}>{t('auth.demoHint')}</Alert>}
      {formError && <Alert kind="error">{formError}</Alert>}
      <form onSubmit={onSubmit} noValidate className="form-stack">
        <Field label={IS_DEMO_MODE ? t('auth.contact') : t('auth.email')} error={errors.contact}>
          <input className="input" type="text" inputMode="email" autoComplete="username" placeholder={IS_DEMO_MODE ? t('auth.contactPlaceholder') : t('auth.emailPlaceholder')}
            value={contact} onChange={(e) => setContact(e.target.value)} />
        </Field>
        <Field label={t('auth.password')} error={errors.password}>
          <PasswordInput autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button type="submit" size="lg" block loading={loading} icon={<LogIn size={20} aria-hidden />}>
          {loading ? t('auth.loggingIn') : t('auth.login')}
        </Button>
      </form>
      <p className="auth-switch">{t('auth.noAccount')} <Link to="/register">{t('auth.registerLink')}</Link></p>
    </AuthLayout>
  );
}
