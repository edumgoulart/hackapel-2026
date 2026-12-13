import { Composition } from "remotion";
import { ArroioPelotas } from "./ArroioPelotas";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ArroioPelotas"
      component={ArroioPelotas}
      durationInFrames={1140}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={{ horasAteCidade: 10, nivelPrevistoCidade: 2 }}
    />
  );
};
