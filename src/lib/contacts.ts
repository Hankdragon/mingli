import site from '../data/site.json';
import { u } from './url';

export type ContactKey = 'line' | 'wechat' | 'phone' | 'mail';
export type ContactItem = {
  key: ContactKey;
  label: string;
  value: string;
  href: string;
  external: boolean;
  qr?: string;
};

const c = site.contacts as Record<string, any>;

/** 電話轉成國際格式的 tel: 連結，國外撥打也能通：0938-407-971 → tel:+886938407971 */
const tel = (num: string, country: string) => {
  const digits = num.replace(/[^\d+]/g, '');
  return `tel:${digits.startsWith('+') ? digits : country + digits.replace(/^0/, '')}`;
};

/** 依 site.json 產生聯絡方式清單；留空或刪掉的欄位不會顯示 */
export const contacts: ContactItem[] = [
  c.line?.url && {
    key: 'line', label: 'LINE', value: c.line.id || '點此加入好友',
    href: c.line.url, external: true, qr: c.line.qr && u(c.line.qr),
  },
  c.wechat?.url && {
    key: 'wechat', label: '微信', value: c.wechat.id || '掃描 QR Code 加好友',
    href: c.wechat.url, external: true, qr: c.wechat.qr && u(c.wechat.qr),
  },
  c.phone && { key: 'phone', label: c.phoneCn ? '電話（台灣）' : '電話', value: c.phone, href: tel(c.phone, '+886'), external: false },
  c.phoneCn && { key: 'phone', label: '電話（中國）', value: c.phoneCn, href: tel(c.phoneCn, '+86'), external: false },
  c.email && { key: 'mail', label: 'Email', value: c.email, href: `mailto:${c.email}`, external: false },
].filter(Boolean) as ContactItem[];

export const primary = contacts.find((x) => x.key === site.booking.primary) ?? contacts[0];
export const qrCodes = contacts.filter((x) => x.qr);
