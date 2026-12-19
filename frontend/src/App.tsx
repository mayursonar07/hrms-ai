import { Route, Routes } from "react-router-dom";
import { Home } from "@/components/Home";
import { ChangePassword } from "@/features/auth/ChangePassword";
import { Login } from "@/components/Login";
import { Shell } from "@/components/Shell";
import { ErrorState } from "@/components/State";
import { RequireAuth, RequireCapability } from "@/components/guards";
import { featureRoutes } from "@/lib/features";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/change-password" element={<ChangePassword />} />
      <Route element={<RequireAuth />}>
        <Route element={<Shell />}>
          <Route index element={<Home />} />
          {featureRoutes.map(({ path, element, capability }) => (
            <Route
              key={path}
              path={path}
              element={
                capability ? (
                  <RequireCapability {...capability} fallback={<ErrorState message="You do not have access to this page." />}>
                    {element}
                  </RequireCapability>
                ) : (
                  element
                )
              }
            />
          ))}
          <Route path="*" element={<ErrorState message="Page not found." />} />
        </Route>
      </Route>
    </Routes>
  );
}
