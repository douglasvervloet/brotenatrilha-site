import io.github.fernandoglatz.igpsmap.domain.MapFileName;
import io.github.fernandoglatz.igpsmap.io.PbfDateReader;
import io.github.fernandoglatz.igpsmap.pipeline.MapRenamer;
import java.nio.file.Path;
import java.time.LocalDate;

/**
 * Move o mapa gerado para a pasta de saída com o nome que o IGPSPORT espera,
 * usando a mesma lógica do app (MapRenamer): país e região do mapa original,
 * data dos dados do PBF e GEOCODE calculado a partir do cabeçalho do mapa gerado.
 *
 * Uso: java -cp <jars do app> Renomear.java <mapa gerado> <nome do original> <pbf> <pasta de saída>
 */
public class Renomear {

    public static void main(String[] args) throws Exception {
        Path gerado = Path.of(args[0]);
        MapFileName original = MapFileName.parse(args[1])
                .orElseThrow(() -> new IllegalArgumentException("Nome de mapa original inválido: " + args[1]));
        LocalDate data = PbfDateReader.resolveDate(Path.of(args[2]));
        Path pastaSaida = Path.of(args[3]);

        Path destino = MapRenamer.rename(gerado, original, data, pastaSaida);
        System.out.println("Mapa salvo em: " + destino);
    }
}
