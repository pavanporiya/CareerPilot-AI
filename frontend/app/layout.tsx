import "./style.css";
export const metadata = {
  title: "CareerPilot AI",
  description: "Private job search workspace",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
