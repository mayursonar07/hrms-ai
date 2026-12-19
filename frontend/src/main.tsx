import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App from "./App";
import { DrawerProvider } from "./lib/drawer";
import { SessionProvider } from "./lib/session";
import "./style.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <SessionProvider>
        <DrawerProvider>
          <App />
        </DrawerProvider>
      </SessionProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
