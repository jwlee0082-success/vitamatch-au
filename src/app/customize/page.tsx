import { SiteHeader } from "@/components/site-header";
import { CustomizeWizard } from "@/components/customize-wizard";

export const metadata = {
  title: "Build your blend — VitaMatch",
  description:
    "Customize a personal nutrition supplement pack matched to your goals and lifestyle.",
};

export default function CustomizePage() {
  return (
    <div className="flex min-h-full flex-col">
      <SiteHeader solid />
      <CustomizeWizard />
    </div>
  );
}
