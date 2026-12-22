type Verifier = { verify(): Promise<string>; clear(): void };
type FirebaseApp = { initializeApp(config: Record<string, string>, name: string): unknown };
type FirebaseAuth = {
  initializeAuth(app: unknown, options: { persistence: unknown }): unknown;
  inMemoryPersistence: unknown;
  RecaptchaVerifier: new (auth: unknown, element: HTMLElement, parameters: { size: 'invisible' }) => Verifier;
};

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_WEB_API_KEY ?? '',
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN ?? '',
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID ?? '',
};
const sdk = 'https://www.gstatic.com/firebasejs/12.5.0/';
let firebase: Promise<{ auth: unknown; RecaptchaVerifier: FirebaseAuth['RecaptchaVerifier'] }> | undefined;

export async function createPhoneVerifier(element: HTMLElement): Promise<Verifier | undefined> {
  if (Object.values(config).every((value) => !value)) return undefined;
  if (Object.values(config).some((value) => !value)) throw new Error('Cấu hình xác minh điện thoại chưa đầy đủ.');
  firebase ??= Promise.all([
    import(/* @vite-ignore */ sdk + 'firebase-app.js') as Promise<FirebaseApp>,
    import(/* @vite-ignore */ sdk + 'firebase-auth.js') as Promise<FirebaseAuth>,
  ]).then(([app, service]) => ({
    auth: service.initializeAuth(app.initializeApp(config, 'gsm08-phone-verification'), { persistence: service.inMemoryPersistence }),
    RecaptchaVerifier: service.RecaptchaVerifier,
  })).catch((error: unknown) => {
    firebase = undefined;
    throw error;
  });
  const { auth, RecaptchaVerifier } = await firebase;
  return new RecaptchaVerifier(auth, element, { size: 'invisible' });
}
