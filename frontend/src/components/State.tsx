export const Loading = () => (
  <p role="status" className="p-6 text-sm text-muted-foreground">
    Loading…
  </p>
);

export const Empty = ({ message }: { message: string }) => (
  <p className="p-6 text-sm text-muted-foreground">{message}</p>
);

export const ErrorState = ({ message }: { message: string }) => (
  <p role="alert" className="m-6 rounded-lg border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
    {message}
  </p>
);
