"""Manual test script to verify launcher login flow."""
import sys
import time
from pathlib import Path

# Test the auth flow
from cybershield.auth import AuthManager
from cybershield.paths import AppPaths

print("Testing launcher auto-login flow...")
print("=" * 60)

# Step 1: Create token
print("\n1. Creating master token...")
token_path = AppPaths.token_path()
token_path.parent.mkdir(parents=True, exist_ok=True)

if token_path.exists():
    master = AuthManager.load(token_path)
    print(f"   ✓ Loaded existing token from {token_path}")
else:
    master = AuthManager.generate_and_save(token_path)
    print(f"   ✓ Generated new token at {token_path}")

# Step 2: Test signing
print("\n2. Testing HMAC signing...")
ts = str(int(time.time()))
sig = AuthManager.sign(ts, master)
print(f"   ✓ Signature generated: {sig[:16]}...")

# Step 3: Test verification
print("\n3. Testing signature verification...")
valid = AuthManager.verify(ts, sig, master)
print(f"   ✓ Verification: {valid}")

if not valid:
    print("   ✗ ERROR: Signature verification failed!")
    sys.exit(1)

# Step 4: Test make_one_time_link (not used by launcher, but verify it exists)
print("\n4. Testing make_one_time_link method...")
try:
    url, nonce = AuthManager.make_one_time_link("http://127.0.0.1:5000", master)
    print(f"   ✓ Method exists and works")
    print(f"   URL: {url[:50]}...")
    print(f"   Nonce: {nonce}")
except AttributeError as e:
    print(f"   ✗ ERROR: {e}")
    sys.exit(1)

print("\n" + "=" * 60)
print("✓ All auth components working correctly!")
print("\nThe launcher should work. Run with:")
print("  python cybershield_app.py --demo")
