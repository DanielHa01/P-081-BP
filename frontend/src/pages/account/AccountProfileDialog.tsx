import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { checkAvatarFile, prepareAvatar, requestAccountProfile, uploadAvatar, useAuth,
  type AccountProfile, type AuthSession, type ProfileChanges } from '@/modules/auth';
import { useRideGateway } from '@/modules/booking';
import { ApiError } from '@/shared/api';
import { AccountAvatar } from '@/shared/ui/AccountAvatar';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { ReconciliationDialog } from '@/shared/ui/ReconciliationDialog';
import { useFeedback } from '@/shared/ui/feedback/feedback-context';
import './account-profile.css';

const secondary = 'gsm:inline-flex gsm:min-h-11 gsm:items-center gsm:justify-center gsm:gap-2 gsm:rounded-xl gsm:border gsm:border-solid gsm:border-[var(--border)] gsm:bg-[var(--surface)] gsm:px-4 gsm:font-semibold gsm:text-[var(--green-dark)] gsm:hover:bg-[var(--green-soft)]';
const fieldLabel = 'gsm:block gsm:text-sm gsm:font-semibold gsm:text-[var(--muted)]';

export function AccountProfileDialog({ session, onClose, returnFocus }: {
  session: AuthSession; onClose: () => void; returnFocus: () => HTMLElement | null;
}) {
  const { demo } = useAuth();
  const rides = useRideGateway();
  const [saving, setSaving] = useState(false);
  const profile = useQuery({
    queryKey: ['account-profile', session.source, session.user.id],
    queryFn: async ({ signal }): Promise<AccountProfile> => {
      if (!demo) return requestAccountProfile(session.user.id, signal);
      const result: AccountProfile = { user: session.user, email: null, bookedTrips: null };
      if (session.roles.includes('customer')) {
        const { items } = await rides.listBookings(undefined, { status: 'CONFIRMED' });
        if (!Array.isArray(items)) throw new Error('Thiếu danh sách chuyến.');
        result.bookedTrips = items.length;
      }
      return result;
    },
    gcTime: 0, staleTime: 0, refetchOnMount: 'always', retry: false,
  });
  return <ReconciliationDialog title="Thông tin cá nhân" returnFocus={returnFocus} onDismiss={saving ? undefined : onClose}
    presentation={{
      className: 'gsm-surface-dialog profile-dialog', headerClassName: 'gsm:flex gsm:shrink-0 gsm:items-center gsm:gap-3',
      copyClassName: 'gsm:min-w-0 gsm:flex-1', actionsClassName: 'profile-content',
      icon: <span className="gsm:grid gsm:size-10 gsm:shrink-0 gsm:place-items-center gsm:rounded-xl gsm:bg-[var(--green-soft)] gsm:text-[var(--green-dark)]"><DesktopIcon name="user" /></span>,
      trailing: <button type="button" aria-label="Đóng thông tin cá nhân" disabled={saving} onClick={onClose}
        className="profile-close"><DesktopIcon name="close" /></button>,
    }}>
    {profile.data ? <ProfileForm profile={profile.data} demo={demo} saving={saving} setSaving={setSaving} onClose={onClose} />
      : profile.isError ? <><p role="alert">{profile.error instanceof ApiError && profile.error.status === 404
        ? 'Phiên bản máy chủ hiện tại chưa hỗ trợ hồ sơ cá nhân.' : 'Chưa tải được thông tin cá nhân.'}</p>
        <button type="button" className={secondary} onClick={() => void profile.refetch()}>Thử lại</button></>
      : <p role="status">Đang tải thông tin cá nhân…</p>}
  </ReconciliationDialog>;
}

function asDemoImage(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

function ProfileForm({ profile, demo, saving, setSaving, onClose }: {
  profile: AccountProfile; demo: boolean; saving: boolean; setSaving: (value: boolean) => void; onClose: () => void;
}) {
  const { applyProfile } = useAuth();
  const publishFeedback = useFeedback();
  const [name, setName] = useState(profile.user.displayName);
  const [photo, setPhoto] = useState<{ file: File; preview: string } | null>(null);
  const [error, setError] = useState('');
  const [photoError, setPhotoError] = useState('');
  const [uploading, setUploading] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const upload = useRef<string | undefined>(undefined);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo.preview); }, [photo]);
  useEffect(() => () => active.current?.abort(), []);
  const nameChanged = name.trim() !== profile.user.displayName;

  function choosePhoto(file?: File) {
    if (!file) return;
    const problem = checkAvatarFile(file);
    setPhotoError(problem ?? '');
    setError('');
    upload.current = undefined;
    setPhoto(problem ? null : { file, preview: URL.createObjectURL(file) });
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (active.current || !name.trim() || (!nameChanged && !photo)) return;
    const controller = new AbortController();
    active.current = controller;
    setSaving(true);
    setError('');
    setPhotoError('');
    let processingPhoto = false;
    let failure = 'Chưa lưu được hồ sơ. Vui lòng thử lại.';
    try {
      const changes: ProfileChanges = {};
      if (nameChanged) changes.display_name = name.trim();
      if (photo) {
        if (!upload.current) {
          processingPhoto = true;
          setUploading(true);
          failure = 'Không đọc được ảnh. Hãy chọn một ảnh JPG, PNG hoặc WebP khác.';
          const image = await prepareAvatar(photo.file);
          controller.signal.throwIfAborted();
          failure = 'Chưa tải được ảnh lên. Kiểm tra kết nối và thử lại.';
          upload.current = demo ? await asDemoImage(image) : await uploadAvatar(image, controller.signal);
          processingPhoto = false;
          if (!controller.signal.aborted) setUploading(false);
        }
        changes.avatar_url = upload.current;
      }
      controller.signal.throwIfAborted();
      failure = 'Chưa lưu được hồ sơ. Vui lòng thử lại.';
      const user = demo ? { ...profile.user, displayName: name.trim(), avatarUrl: upload.current ?? profile.user.avatarUrl }
        : (await requestAccountProfile(profile.user.id, controller.signal, changes)).user;
      if (controller.signal.aborted) return;
      applyProfile(user);
      publishFeedback('Đã cập nhật thông tin cá nhân');
      onClose();
    } catch {
      if (!controller.signal.aborted) (processingPhoto ? setPhotoError : setError)(failure);
    } finally {
      if (!controller.signal.aborted) { setUploading(false); setSaving(false); }
      active.current = null;
    }
  }

  const openPicker = () => input.current?.click();
  return <form onSubmit={save} className="profile-form">
    <div className="profile-body">
      <div className="profile-portrait">
        <svg className="profile-waves" viewBox="0 0 480 124" preserveAspectRatio="none" aria-hidden="true">
          <path d="M-8 18C72 20 128 121 220 98S385 14 488 10V47C372 50 326 113 235 116S67 57-8 55Z" />
          <path className="profile-contour" d="M-8 5C82 7 130 107 216 85S385 1 488-3M-8 66C71 70 132 145 231 127S389 66 488 60" />
        </svg>
        <div className="profile-avatar-wrap">
          <AccountAvatar url={photo && !photoError ? photo.preview : profile.user.avatarUrl} name={name || profile.user.displayName} />
          <button type="button" className="profile-camera" aria-label="Chọn ảnh đại diện" disabled={saving} onClick={openPicker}><DesktopIcon name="camera" /></button>
        </div>
        <input hidden type="file" ref={input} aria-label="Ảnh đại diện" accept="image/jpeg,image/png,image/webp"
          onChange={(event) => { choosePhoto(event.target.files?.[0]); event.target.value = ''; }} />
        <button type="button" className={`${secondary} profile-pick`} disabled={saving} onClick={openPicker}>Đổi ảnh đại diện</button>
        <small className="profile-photo-note" role="status">{uploading ? 'Đang tải ảnh…' : photo && !photoError ? 'Ảnh xem trước · Chưa lưu vào hồ sơ' : 'JPG, PNG hoặc WebP · Tối đa 5 MB'}</small>
        {photoError && <p className="profile-error" role="alert">{photoError}</p>}
      </div>
    <div><label><span className={fieldLabel}>Tên hiển thị</span>
      <input className="profile-name" aria-invalid={!name.trim()} aria-describedby={!name.trim() ? 'profile-name-error' : undefined}
        required maxLength={120} value={name} autoComplete="nickname" disabled={saving} onChange={(event) => setName(event.target.value)} />
    </label>{!name.trim() && <p className="profile-error" id="profile-name-error" role="alert">Hãy nhập tên hiển thị.</p>}</div>
    <div><span className={fieldLabel}>Email đăng nhập</span>
      <div className="profile-email"><DesktopIcon name="mail" /><span>{profile.email ?? (demo ? 'Tài khoản trải nghiệm' : 'Chưa có email liên kết')}</span><DesktopIcon name="lock" size={16} /></div>
    </div>
    {profile.bookedTrips !== null && <Link to="/customer/trips" aria-disabled={saving || undefined}
      title="Đếm chuyến đã xác nhận. Chuyến đã hủy vẫn có trong lịch sử."
      tabIndex={saving ? -1 : undefined} onClick={(event) => { if (saving) event.preventDefault(); else onClose(); }}
      className="profile-trips gsm:flex gsm:min-h-14 gsm:items-center gsm:gap-3 gsm:rounded-xl gsm:bg-[var(--green-soft)] gsm:px-4 gsm:py-2 gsm:font-semibold gsm:text-[var(--green-dark)] gsm:no-underline gsm:hover:underline">
      <DesktopIcon name="route" size={23} />
      <span className="gsm:flex-1"><strong className="gsm:tabular-nums">{profile.bookedTrips.toLocaleString('vi-VN')}</strong> chuyến đã đặt</span>
      <DesktopIcon name="chevron" size={18} />
    </Link>}
    </div>
    <footer className="profile-footer">
    {error && <p role="alert" className="profile-error">{error}</p>}
    <button type="submit" disabled={saving || !name.trim() || (!nameChanged && !photo)}
      className="profile-save" aria-busy={saving}>
      {saving ? <span aria-hidden="true" className="profile-spinner" /> : <DesktopIcon name="check" size={19} />}
      {saving ? 'Đang lưu…' : 'Lưu thay đổi'}
    </button>
    </footer>
  </form>;
}
