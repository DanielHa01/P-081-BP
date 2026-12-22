import { apiRequest, readApiData, validateContractData } from '@/shared/api';
import { env } from '@/shared/config';
import type { AuthSession } from '../model/roles';
import { parseUser } from './auth.gateway';

export type AccountProfile = { user: AuthSession['user']; email: string | null; bookedTrips: number | null };
export type ProfileChanges = { display_name?: string; avatar_url?: string };

export async function requestAccountProfile(userId: string, signal: AbortSignal, changes?: ProfileChanges): Promise<AccountProfile> {
  const response = await apiRequest('/api/v1/auth/profile', changes
    ? { method: 'PATCH', json: changes, signal } : { signal, cache: 'no-store' });
  const data = validateContractData('AccountProfile', readApiData(response));
  const { user } = parseUser(data.user);
  if (user.id !== userId) throw new Error('Phiên đăng nhập đã thay đổi.');
  return { user, email: data.email as string | null, bookedTrips: data.booked_trip_count as number | null };
}

export function checkAvatarFile(file: File) {
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) return 'Hãy chọn ảnh JPG, PNG hoặc WebP.';
  if (!file.size || file.size > 5 * 1024 * 1024) return 'Hãy chọn ảnh có dung lượng tối đa 5 MB.';
  return null;
}

export async function prepareAvatar(file: File): Promise<Blob> {
  // Drawing only the pixels keeps photo metadata (including GPS) out of the uploaded avatar.
  const photo = await createImageBitmap(file);
  try {
    const scale = Math.min(1, 512 / Math.max(photo.width, photo.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(photo.width * scale));
    canvas.height = Math.max(1, Math.round(photo.height * scale));
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Cannot decode image');
    ctx.drawImage(photo, 0, 0, canvas.width, canvas.height);
    return await new Promise<Blob>((resolve, reject) => canvas.toBlob(
      (blob) => blob ? resolve(blob) : reject(new Error('Cannot encode image')), file.type, 0.88,
    ));
  } finally {
    photo.close();
  }
}

export async function uploadAvatar(image: Blob, signal: AbortSignal): Promise<string> {
  const { cloudinaryCloudName: cloud, cloudinaryUploadPreset: preset, cloudinaryFolder: folder } = env;
  const form = new FormData();
  const extension = image.type === 'image/jpeg' ? 'jpg' : image.type.split('/')[1];
  const uploadId = crypto.getRandomValues(new Uint32Array(3)).join('-');
  form.set('file', image, `avatar-${uploadId}.${extension}`);
  form.set('upload_preset', preset);
  form.set('folder', folder);
  const response = await fetch(`https://api.cloudinary.com/v1_1/${encodeURIComponent(cloud)}/image/upload`, {
    method: 'POST', body: form, credentials: 'omit', referrerPolicy: 'no-referrer',
    signal: AbortSignal.any([signal, AbortSignal.timeout(45_000)]),
  });
  if (!response.ok) throw new Error('Cloud upload failed');
  const { secure_url: url } = await response.json();
  if (typeof url !== 'string' || !url.startsWith(`https://res.cloudinary.com/${cloud}/image/upload/`)) {
    throw new Error('Invalid image URL');
  }
  return url;
}
