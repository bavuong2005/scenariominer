import type { Metadata } from "next";
import Script from "next/script";
import CursorSpotlight from "./CursorSpotlight";
import "@fontsource/be-vietnam-pro/vietnamese-400.css";
import "@fontsource/be-vietnam-pro/latin-ext-400.css";
import "@fontsource/be-vietnam-pro/latin-400.css";
import "@fontsource/be-vietnam-pro/vietnamese-500.css";
import "@fontsource/be-vietnam-pro/latin-ext-500.css";
import "@fontsource/be-vietnam-pro/latin-500.css";
import "@fontsource/be-vietnam-pro/vietnamese-600.css";
import "@fontsource/be-vietnam-pro/latin-ext-600.css";
import "@fontsource/be-vietnam-pro/latin-600.css";
import "@fontsource/be-vietnam-pro/vietnamese-700.css";
import "@fontsource/be-vietnam-pro/latin-ext-700.css";
import "@fontsource/be-vietnam-pro/latin-700.css";
import "@fontsource/jetbrains-mono/vietnamese-400.css";
import "@fontsource/jetbrains-mono/latin-ext-400.css";
import "@fontsource/jetbrains-mono/latin-400.css";
import "@fontsource/jetbrains-mono/vietnamese-500.css";
import "@fontsource/jetbrains-mono/latin-ext-500.css";
import "@fontsource/jetbrains-mono/latin-500.css";
import "@fontsource/jetbrains-mono/vietnamese-600.css";
import "@fontsource/jetbrains-mono/latin-ext-600.css";
import "@fontsource/jetbrains-mono/latin-600.css";
import "./globals.css";

const description = "Tìm cut-in, phanh gấp, người đi bộ băng ngang trong log lái xe Argoverse 2, xuất OpenSCENARIO chạy trên esmini và CARLA, người duyệt chấp nhận rồi mới vào thư viện.";

// R63: thẻ chia sẻ (og/twitter) để link gửi qua chat có tiêu đề và mô tả.
export const metadata: Metadata = {
  title: "ScenarioMiner · Từ log lái xe tới kịch bản mô phỏng đã duyệt",
  description,
  applicationName: "ScenarioMiner",
  openGraph: { type: "website", siteName: "ScenarioMiner", locale: "vi_VN",
    title: "ScenarioMiner · Từ log lái xe tới kịch bản mô phỏng đã duyệt", description },
  twitter: { card: "summary", title: "ScenarioMiner", description },
};

// Mặc định luôn là giao diện sáng, bỏ qua chế độ tối của hệ điều hành; chỉ tối khi người dùng tự bật bằng nút chuyển.
const themeBootstrap = "try {\n" +
  "  const saved = localStorage.getItem(\"scenariominer-theme\");\n" +
  "  document.documentElement.dataset.theme = saved === \"dark\" ? \"dark\" : \"light\";\n" +
  "} catch {\n" +
  "  document.documentElement.dataset.theme = \"light\";\n" +
  "}";

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="vi" suppressHydrationWarning>
    <head><Script id="theme-bootstrap" strategy="beforeInteractive">{themeBootstrap}</Script></head>
    <body>{children}<CursorSpotlight /></body>
  </html>;
}
