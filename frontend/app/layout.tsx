import '@fontsource-variable/archivo/wdth.css';
import './globals.css';
import type { Metadata, Viewport } from 'next';
import { Chrome } from '@/components/chrome';

export const metadata: Metadata = { title: 'Parallax', description: 'A vulnerability scanner, an intrusion detector and a security assistant that run on your own computer.' };
export const viewport: Viewport = { themeColor: '#191B2C', colorScheme: 'dark' };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><Chrome>{children}</Chrome></body></html>;
}
