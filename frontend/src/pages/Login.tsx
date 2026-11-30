import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

export const Login: React.FC = () => {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!email.trim() || !password.trim()) {
      setError('Please enter both email and password.');
      return;
    }

    localStorage.setItem('zyro_user', JSON.stringify({ email: email.trim() }));
    navigate('/dashboard');
  };

  return (
    <div className="new-analysis-page">
      <div className="container">
        <section className="new-analysis-hero">
          <p className="eyebrow">Account Access</p>
          <h1 className="page-title">Login</h1>
          <p className="page-description">
            Sign in to access your Zyro developer workflow dashboard and analysis reports.
          </p>
        </section>

        <section style={{ maxWidth: 480, margin: '0 auto' }}>
          <form
            onSubmit={handleSubmit}
            style={{
              border: '2px solid #000',
              background: '#fff',
              padding: '32px',
              display: 'flex',
              flexDirection: 'column',
              gap: '20px',
            }}
          >
            {error && (
              <div
                style={{
                  border: '1px solid #000',
                  background: '#f5f5f5',
                  padding: '10px 14px',
                  fontSize: '13px',
                  fontWeight: 600,
                }}
              >
                {error}
              </div>
            )}

            <div className="input-group" style={{ margin: 0 }}>
              <label className="input-label" htmlFor="login-email">
                EMAIL ADDRESS
              </label>
              <input
                id="login-email"
                type="email"
                className="input-field"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="input-group" style={{ margin: 0 }}>
              <label className="input-label" htmlFor="login-password">
                PASSWORD
              </label>
              <input
                id="login-password"
                type="password"
                className="input-field"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button
              type="submit"
              className="btn"
              style={{ width: '100%', justifyContent: 'center', marginTop: '4px' }}
            >
              LOGIN ↗
            </button>

            <p style={{ margin: 0, textAlign: 'center', fontSize: '13px', color: '#444' }}>
              Don&apos;t have an account?{' '}
              <Link to="/signup" style={{ color: '#000', fontWeight: 700, textDecoration: 'underline' }}>
                Sign up
              </Link>
            </p>
          </form>
        </section>
      </div>
    </div>
  );
};
