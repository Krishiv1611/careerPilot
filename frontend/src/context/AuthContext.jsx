import { useState, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import api from '../services/api';
import { AuthContext } from './auth-context';
import { apiErrorMessage } from '../app/api-errors';
import { safeNextPath } from '../app/auth-redirect';

const BOOTSTRAP_TIMEOUT_MS = 8000;

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);
    const [bootError, setBootError] = useState('');
    const navigate = useNavigate();
    const location = useLocation();

    useEffect(() => {
        let cancelled = false;
        const checkUser = async () => {
            try {
                const response = await api.get('/auth/me', { timeout: BOOTSTRAP_TIMEOUT_MS });
                if (!cancelled) setUser(response.data);
            } catch (error) {
                if (cancelled) return;
                setUser(null);
                // A 401 just means "not signed in"; anything else means we couldn't reach the API.
                if (error?.response?.status !== 401) {
                    setBootError('CareerPilot could not reach its server. Check your connection and reload.');
                }
            } finally {
                if (!cancelled) setLoading(false);
            }
        };
        checkUser();
        return () => {
            cancelled = true;
        };
    }, []);

    const login = async (email, password) => {
        try {
            await api.post('/auth/login', new URLSearchParams({
                username: email,
                password: password
            }), {
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded'
                }
            });

            const userResponse = await api.get('/auth/me');
            setUser(userResponse.data);
            setBootError('');
            navigate(location.state?.from?.pathname || safeNextPath(location.search), { replace: true });
            return { success: true };
        } catch (error) {
            return {
                success: false,
                error: apiErrorMessage(error)
            };
        }
    };

    const signup = async (email, password, fullName) => {
        try {
            await api.post('/auth/signup', {
                email,
                password,
                full_name: fullName
            });
            return await login(email, password);
        } catch (error) {
            return {
                success: false,
                error: apiErrorMessage(error)
            };
        }
    };

    const logout = async () => {
        await api.post('/auth/logout').catch(() => null);
        setUser(null);
        navigate('/login');
    };

    if (loading) {
        return (
            <div role="status" aria-live="polite" style={{ padding: '2rem', textAlign: 'center' }}>
                Loading…
            </div>
        );
    }

    return (
        <AuthContext.Provider value={{ user, login, signup, logout, loading, bootError }}>
            {bootError && !user && (
                <div role="alert" style={{ padding: '0.75rem 1rem', textAlign: 'center' }}>
                    {bootError}
                </div>
            )}
            {children}
        </AuthContext.Provider>
    );
};
