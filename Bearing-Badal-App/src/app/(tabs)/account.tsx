import { Button } from "@/components/button";
import { Card } from "@/components/card";
import { Screen } from "@/components/screen";
import { Typography } from "@/components/typography";
import { useDemo } from "@/features/demo/provider";
export default function AccountScreen() {
  const { signOut, reset } = useDemo();
  return (
    <Screen>
      <Typography variant="eyebrow">YOUR ACCOUNT</Typography>
      <Typography variant="title">Good to see you.</Typography>
      <Card>
        <Typography variant="heading">Demo Engineering Co.</Typography>
        <Typography>Demo Customer</Typography>
        <Typography variant="caption">
          demo.customer · Sample account
        </Typography>
      </Card>
      <Card>
        <Typography variant="heading">Need a hand?</Typography>
        <Typography variant="caption">
          Contact the business for access, password resets or help with a quote.
          Contact details will be added before launch.
        </Typography>
      </Card>
      <Button title="Reset sample requests" secondary onPress={reset} />
      <Button title="Sign out" onPress={signOut} />
      <Typography variant="caption">
        Bearing Badal · 0.1.0 · Demo preview
      </Typography>
    </Screen>
  );
}
