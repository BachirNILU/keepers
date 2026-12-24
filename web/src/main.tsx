import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { ClientGallery } from "./ClientGallery";
import "./index.css";

const queries = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false, staleTime: 2000 } } });
const gallery = location.pathname.match(/\/g\/([\w-]+)\/?$/);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queries}>{gallery ? <ClientGallery token={gallery[1]} /> : <App />}</QueryClientProvider>
  </StrictMode>,
);
