import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

export const Signup: React.FC = () => {
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!name.trim() || !email.trim() || !phone.trim()) {
      setError('Please fill in your name, email, and phone number.');
      return;
    }

    localStorage.setItem(
      'zyro_user',
      JSON.stringify({
        name: name.trim(),
        email: email.trim(),
        phone: phone.trim(),
      })
    );
    navigate('/dashboard');
  };

  return (
    <div className="new-analysis-page">
      <div className="container">
        <section className="new-analysis-hero">
          <p className="eyebrow">Create Account</p>
          <h1 className="page-title">Sign Up</h1>
          <p className="page-description">
            Register to start analyzing repositories and managing your AI workflow reports.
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
              <label className="input-label" htmlFor="signup-name">
                FULL NAME
              </label>
              <input
                id="signup-name"
                type="text"
                className="input-field"
                placeholder="John Doe"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>

            <div className="input-group" style={{ margin: 0 }}>
              <label className="input-label" htmlFor="signup-email">
                EMAIL ADDRESS
              </label>
              <input
                id="signup-email"
                type="email"
                className="input-field"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="input-group" style={{ margin: 0 }}>
              <label className="input-label" htmlFor="signup-phone">
                PHONE NUMBER
              </label>
              <input
                id="signup-phone"
                type="tel"
                className="input-field"
                placeholder="+1 (555) 000-0000"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
              />
            </div>

            <div className="input-group" style={{ margin: 0 }}>
              <label className="input-label" htmlFor="signup-password">
                PASSWORD
              </label>
              <input
                id="signup-password"
                type="password"
                className="input-field"
                placeholder="Create a password"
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
              CREATE ACCOUNT ↗
            </button>

            <p style={{ margin: 0, textAlign: 'center', fontSize: '13px', color: '#444' }}>
              Already have an account?{' '}
              <Link to="/login" style={{ color: '#000', fontWeight: 700, textDecoration: 'underline' }}>
                Login
              </Link>
            </p>
          </form>
        </section>
      </div>
    </div>
  );
};
