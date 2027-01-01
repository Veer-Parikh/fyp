import '@fontsource-variable/archivo/wdth.css';
import './globals.css';
import type { Metadata, Viewport } from 'next';
import { Chrome } from '@/components/chrome';

export const metadata: Metadata = { title: 'Parallax', description: 'See what is open on a system and what is attacking it, lined up.' };
export const viewport: Viewport = { themeColor: '#191B2C', colorScheme: 'dark' };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><Chrome>{children}</Chrome></body></html>;
}
