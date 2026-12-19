import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "@/App";
import { setToken } from "@/lib/api/client";
import { renderAt } from "./helpers";

beforeEach(() => {
  sessionStorage.clear();
  setToken("tok");
});

it("renders top bar, sidebar and workspace together", async () => {
  renderAt(<App />);
  expect(await screen.findByRole("heading", { name: "Welcome" })).toBeInTheDocument();
  expect(screen.getByRole("banner")).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
  expect(screen.getByRole("main")).toBeInTheDocument();
});

it.todo("TODO(post-dev): opens and closes the drawer on demand — drawer opens via 'View my access', Escape closes it");

it.todo("TODO(post-dev): shows a fallback for unknown routes — unknown route shows 'Page not found.'");

it.todo("TODO(post-dev): shows API errors without stack traces — 500 shows a generic alert, no stack text");
