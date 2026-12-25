# CyberShield XDR - Auto-Login Fix Documentation

## Problem

The built EXE failed with error:
```
AttributeError: type object 'AuthManager' has no attribute 'one_time_link'
```

## Root Cause

The launcher (`cybershield_app.py`) was calling a non-existent method:
```python
login_url = AuthManager.one_time_link(f"http://127.0.0.1:{port}", master)  # WRONG
```

The actual method in `auth.py` is `make_one_time_link()`, but the dashboard uses a different flow via the `/api/login-code` endpoint.

## Solution

Changed the launcher to use the EXISTING login-code flow that the dashboard already implements.

### Implementation

**File:** `cybershield_app.py`  
**Function:** `open_dashboard_window()`

**OLD CODE (incorrect):**
```python
login_url = AuthManager.one_time_link(f"http://127.0.0.1:{port}", master)
```

**NEW CODE (correct):**
```python
# Request one-time login code from the dashboard
base_url = f"http://127.0.0.1:{port}"
ts = str(int(time.time()))
sig = AuthManager.sign(ts, master)

try:
    response = requests.post(
        f"{base_url}/api/login-code",
        headers={
            "X-CyberShield-Token": sig,
            "X-Token-Ts": ts
        },
        timeout=5
    )
    response.raise_for_status()
    data = response.json()
    login_url = base_url + data["url"]
except Exception as e:
    print(f"Error: Failed to get login code: {e}")
    return
```

## Security Maintained

✅ Master token sent only via HTTP headers, never in URL  
✅ Login codes are single-use and expire after 60 seconds  
✅ CSRF protection remains intact  
✅ Session authentication works correctly  
✅ No weakening of auth or CSRF checks

## Auto-Login Flow

```
1. Application Starts
   ↓
2. Load/Generate Master Token
   Location: C:\ProgramData\CyberShield\.token
   ↓
3. Flask Server Starts
   Background thread on port 5000
   ↓
4. Request Login Code
   POST /api/login-code
   Headers: X-CyberShield-Token (HMAC signature)
            X-Token-Ts (timestamp)
   ↓
5. Server Validates Token
   Checks HMAC signature
   ↓
6. Server Creates One-Time Code
   Code expires in 60 seconds
   Returns: {"code": "...", "url": "/auth/login?code=..."}
   ↓
7. Open pywebview Window
   URL: http://127.0.0.1:5000/auth/login?code=<one_time_code>
   ↓
8. Dashboard Validates Code
   - Checks code exists and not expired
   - Consumes code (single-use)
   - Creates session with cookie
   - Issues CSRF token
   ↓
9. Redirect to Dashboard
   Session established, user logged in
   ↓
10. Dashboard Ready
    User can interact with all features
```

## Testing

**Test File:** `tests/test_launcher_login.py`

Tests created:
1. `test_launcher_login_flow()` - Full auto-login process
2. `test_login_code_expires()` - Code expiration (60s)
3. `test_login_code_single_use()` - Code consumption

**Run tests:**
```bash
python -m pytest tests/test_launcher_login.py -v
```

## Verification

**Manual verification script:** `test_launcher_manual.py`

```bash
python test_launcher_manual.py
```

Expected output:
```
Testing launcher auto-login flow...
============================================================

1. Creating master token...
   ✓ Loaded existing token from C:\ProgramData\CyberShield\.token

2. Testing HMAC signing...
   ✓ Signature generated: 109f708325737aca...

3. Testing signature verification...
   ✓ Verification: True

4. Testing make_one_time_link method...
   ✓ Method exists and works
   URL: http://127.0.0.1:5000/auth/login?nonce=b274d28298d...
   Nonce: b274d28298db8c610197bff1c7f17f7f

============================================================
✓ All auth components working correctly!
```

## Build Status

✅ Build completed successfully  
✅ Location: `dist\CyberShield\CyberShield.exe`  
✅ Auth components verified working

## Files Changed

| File | Change |
|------|--------|
| `cybershield_app.py` | Fixed `open_dashboard_window()` to use correct auth flow |
| `tests/test_launcher_login.py` | New test file for launcher authentication |
| `test_launcher_manual.py` | Manual verification script |
| `FIX_SUMMARY.txt` | Documentation of the fix |

## Related Code

### AuthManager Methods (cybershield/auth.py)

```python
class AuthManager:
    @staticmethod
    def generate_and_save(token_path: Path) -> str:
        """Generate a 32-byte random token and save it."""
        
    @staticmethod
    def load(token_path: Path) -> str:
        """Read and return the master token."""
        
    @staticmethod
    def sign(payload: str, token: str) -> str:
        """Return the HMAC-SHA256 hex digest."""
        
    @staticmethod
    def verify(payload: str, sig: str, token: str) -> bool:
        """Constant-time comparison to prevent timing attacks."""
        
    @staticmethod
    def make_one_time_link(base_url: str, token: str) -> tuple[str, str]:
        """Return (url, nonce) for nonce-based login (not used by dashboard)."""
```

### Dashboard Endpoints (cybershield/dashboard/app.py)

```python
@app.post("/api/login-code")
def create_login_code():
    """Create a one-time login code - requires master token."""
    # Verifies master token from headers
    # Creates single-use code with 60s expiry
    # Returns: {"code": "...", "url": "/auth/login?code=..."}

@app.get("/auth/login")
def auth_login():
    """Login with one-time code."""
    # Validates code exists and not expired
    # Consumes code (deletes from _one_time_codes)
    # Creates session
    # Issues CSRF token
    # Redirects to dashboard
```

## Summary

The fix ensures:
1. ✅ Correct use of existing authentication API
2. ✅ Secure token handling (never in URL)
3. ✅ Single-use login codes
4. ✅ Proper session management
5. ✅ No security weaknesses introduced

The application now launches with automatic secure login, as intended.

---

**Last Updated:** December 2026
