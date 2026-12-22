// Local Auth Emulator only. Print the latest code for exactly the requested test number.
const input = process.argv[2]?.replace(/[\s.-]/g, '') ?? '';
const phone = input.startsWith('0') ? '+84' + input.slice(1) : input;
if (process.argv.length !== 3 || !/^\+84[35789]\d{8}$/.test(phone)) {
  console.error('Usage: docker compose exec auth-emulator node /app/otp.mjs <Vietnamese-test-number>');
  process.exit(1);
}
try {
  const response = await fetch('http://127.0.0.1:9099/emulator/v1/projects/demo-gsm08/verificationCodes',
    { signal: AbortSignal.timeout(5000) });
  if (!response.ok) throw new Error('emulator unavailable');
  const data = await response.json();
  const code = data.verificationCodes?.filter((item) => item.phoneNumber === phone).at(-1)?.code;
  if (!code) throw new Error('no code');
  console.log(code);
} catch {
  console.error('No code available. Request an OTP on /login first and check auth-emulator health.');
  process.exit(1);
}
