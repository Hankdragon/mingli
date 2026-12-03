import site from '../data/site.json';

export type ContactItem = {
  key: 'line' | 'phone' | 'mail' | 'instagram' | 'facebook';
  label: string;
  value: string;
  href: string;
  external: boolean;
};

const c = site.contacts as Record<string, any>;

const handle = (url: string) => {
  try {
    return '@' + new URL(url).pathname.split('/').filter(Boolean).pop();
  } catch {
    return url;
  }
};

/** 依 site.json 產生聯絡方式清單；留空的欄位不會顯示 */
export const contacts: ContactItem[] = [
  c.line?.id && { key: 'line', label: 'LINE', value: c.line.id, href: c.line.url, external: true },
  c.phone && { key: 'phone', label: '電話', value: c.phone, href: `tel:${c.phone.replace(/[^\d+]/g, '')}`, external: false },
  c.email && { key: 'mail', label: 'Email', value: c.email, href: `mailto:${c.email}`, external: false },
  c.instagram && { key: 'instagram', label: 'Instagram', value: handle(c.instagram), href: c.instagram, external: true },
  c.facebook && { key: 'facebook', label: 'Facebook', value: handle(c.facebook), href: c.facebook, external: true },
].filter(Boolean) as ContactItem[];

export const primary = contacts.find((x) => x.key === site.booking.primary) ?? contacts[0];
