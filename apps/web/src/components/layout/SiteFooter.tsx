import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-border bg-surface">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-6 text-xs text-muted md:flex-row md:items-center md:justify-between md:px-6">
        <div className="flex items-center gap-3">
          <span className="font-semibold tracking-wider text-ink">SLASH</span>
          <span>Campaign management and social media intelligence</span>
        </div>
        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-6">
          <Link href="/contact" className="hover:text-ink hover:underline">
            Contact
          </Link>
          <Link href="/privacy-policy" className="hover:text-ink hover:underline">
            Privacy Policy
          </Link>
          <Link href="/terms-and-conditions" className="hover:text-ink hover:underline">
            Terms and Conditions
          </Link>
        </nav>
      </div>
    </footer>
  );
}
