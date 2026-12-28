/*
   Licensed to the Apache Software Foundation (ASF) under one or more
   contributor license agreements.  See the NOTICE file distributed with
   this work for additional information regarding copyright ownership.
   The ASF licenses this file to You under the Apache License, Version 2.0
   (the "License"); you may not use this file except in compliance with
   the License.  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
*/
var showControllersOnly = false;
var seriesFilter = "";
var filtersOnlySampleSeries = true;

/*
 * Add header in statistics table to group metrics by category
 * format
 *
 */
function summaryTableHeader(header) {
    var newRow = header.insertRow(-1);
    newRow.className = "tablesorter-no-sort";
    var cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Requests";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 3;
    cell.innerHTML = "Executions";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 7;
    cell.innerHTML = "Response Times (ms)";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Throughput";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 2;
    cell.innerHTML = "Network (KB/sec)";
    newRow.appendChild(cell);
}

/*
 * Populates the table identified by id parameter with the specified data and
 * format
 *
 */
function createTable(table, info, formatter, defaultSorts, seriesIndex, headerCreator) {
    var tableRef = table[0];

    // Create header and populate it with data.titles array
    var header = tableRef.createTHead();

    // Call callback is available
    if(headerCreator) {
        headerCreator(header);
    }

    var newRow = header.insertRow(-1);
    for (var index = 0; index < info.titles.length; index++) {
        var cell = document.createElement('th');
        cell.innerHTML = info.titles[index];
        newRow.appendChild(cell);
    }

    var tBody;

    // Create overall body if defined
    if(info.overall){
        tBody = document.createElement('tbody');
        tBody.className = "tablesorter-no-sort";
        tableRef.appendChild(tBody);
        var newRow = tBody.insertRow(-1);
        var data = info.overall.data;
        for(var index=0;index < data.length; index++){
            var cell = newRow.insertCell(-1);
            cell.innerHTML = formatter ? formatter(index, data[index]): data[index];
        }
    }

    // Create regular body
    tBody = document.createElement('tbody');
    tableRef.appendChild(tBody);

    var regexp;
    if(seriesFilter) {
        regexp = new RegExp(seriesFilter, 'i');
    }
    // Populate body with data.items array
    for(var index=0; index < info.items.length; index++){
        var item = info.items[index];
        if((!regexp || filtersOnlySampleSeries && !info.supportsControllersDiscrimination || regexp.test(item.data[seriesIndex]))
                &&
                (!showControllersOnly || !info.supportsControllersDiscrimination || item.isController)){
            if(item.data.length > 0) {
                var newRow = tBody.insertRow(-1);
                for(var col=0; col < item.data.length; col++){
                    var cell = newRow.insertCell(-1);
                    cell.innerHTML = formatter ? formatter(col, item.data[col]) : item.data[col];
                }
            }
        }
    }

    // Add support of columns sort
    table.tablesorter({sortList : defaultSorts});
}

$(document).ready(function() {

    // Customize table sorter default options
    $.extend( $.tablesorter.defaults, {
        theme: 'blue',
        cssInfoBlock: "tablesorter-no-sort",
        widthFixed: true,
        widgets: ['zebra']
    });

    var data = {"OkPercent": 6.557377049180328, "KoPercent": 93.44262295081967};
    var dataset = [
        {
            "label" : "FAIL",
            "data" : data.KoPercent,
            "color" : "#FF6347"
        },
        {
            "label" : "PASS",
            "data" : data.OkPercent,
            "color" : "#9ACD32"
        }];
    $.plot($("#flot-requests-summary"), dataset, {
        series : {
            pie : {
                show : true,
                radius : 1,
                label : {
                    show : true,
                    radius : 3 / 4,
                    formatter : function(label, series) {
                        return '<div style="font-size:8pt;text-align:center;padding:2px;color:white;">'
                            + label
                            + '<br/>'
                            + Math.round10(series.percent, -2)
                            + '%</div>';
                    },
                    background : {
                        opacity : 0.5,
                        color : '#000'
                    }
                }
            }
        },
        legend : {
            show : true
        }
    });

    // Creates APDEX table
    createTable($("#apdexTable"), {"supportsControllersDiscrimination": true, "overall": {"data": [0.06557377049180328, 500, 1500, "Total"], "isController": false}, "titles": ["Apdex", "T (Toleration threshold)", "F (Frustration threshold)", "Label"], "items": [{"data": [0.0, 500, 1500, "API 02 - POST /api/data/import (Noisy PNG)"], "isController": false}, {"data": [0.0, 500, 1500, "API 07 - POST /api/predictions (U-Net)"], "isController": false}, {"data": [0.0, 500, 1500, "API 03 - GET /api/images/{id}"], "isController": false}, {"data": [0.0, 500, 1500, "API 01 - GET /api/models"], "isController": false}, {"data": [0.0, 500, 1500, "API 09 - GET /api/predictions/{unetId}"], "isController": false}, {"data": [0.0, 500, 1500, "API 13 - GET /api/observations?limit=20"], "isController": false}, {"data": [1.0, 500, 1500, "Keycloak 01 - GET OIDC Authorize (PKCE S256)"], "isController": false}, {"data": [0.0, 500, 1500, "API 05 - POST /api/predictions (DnCNN)"], "isController": false}, {"data": [0.0, 500, 1500, "API 10 - POST /api/comparisons"], "isController": false}, {"data": [0.0, 500, 1500, "Keycloak 03 - POST Token Exchange"], "isController": false}, {"data": [0.0, 500, 1500, "Keycloak 02 - POST Credentials"], "isController": false}, {"data": [1.0, 500, 1500, "Public 01 - GET / (Frontend)"], "isController": false}, {"data": [0.0, 500, 1500, "API 12 - GET /api/predictions?limit=20"], "isController": false}, {"data": [0.0, 500, 1500, "API 08 - GET /api/predictions/{dncnnId}"], "isController": false}, {"data": [1.0, 500, 1500, "Public 02 - GET Keycloak OIDC Discovery"], "isController": false}, {"data": [0.0, 500, 1500, "API 11 - GET /api/observations/{id}"], "isController": false}, {"data": [0.0, 500, 1500, "API 06 - POST /api/data/import (Reference PNG)"], "isController": false}, {"data": [1.0, 500, 1500, "Security 03 - GET /api/models (Unauthenticated -> 401)"], "isController": false}, {"data": [0.0, 500, 1500, "API 04 - GET /api/images/{id}/content"], "isController": false}]}, function(index, item){
        switch(index){
            case 0:
                item = item.toFixed(3);
                break;
            case 1:
            case 2:
                item = formatDuration(item);
                break;
        }
        return item;
    }, [[0, 0]], 3);

    // Create statistics table
    createTable($("#statisticsTable"), {"supportsControllersDiscrimination": true, "overall": {"data": ["Total", 61, 57, 93.44262295081967, 15.278688524590162, 3, 241, 5.0, 22.0, 75.59999999999997, 241.0, 1.2736991564353126, 1.0362059751628663, 0.6316498906393552], "isController": false}, "titles": ["Label", "#Samples", "FAIL", "Error %", "Average", "Min", "Max", "Median", "90th pct", "95th pct", "99th pct", "Transactions/s", "Received", "Sent"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 1, 1, 100.0, 22.0, 22, 22, 22.0, 22.0, 22.0, 22.0, 45.45454545454545, 26.811079545454547, 637.6065340909091], "isController": false}, {"data": ["API 07 - POST /api/predictions (U-Net)", 1, 1, 100.0, 5.0, 5, 5, 5.0, 5.0, 5.0, 5.0, 200.0, 117.96875, 72.65625], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 1, 1, 100.0, 7.0, 7, 7, 7.0, 7.0, 7.0, 7.0, 142.85714285714286, 84.26339285714286, 27.34375], "isController": false}, {"data": ["API 01 - GET /api/models", 1, 1, 100.0, 195.0, 195, 195, 195.0, 195.0, 195.0, 195.0, 5.128205128205129, 3.0248397435897436, 0.9314903846153846], "isController": false}, {"data": ["API 09 - GET /api/predictions/{unetId}", 15, 15, 100.0, 4.333333333333334, 3, 6, 4.0, 5.4, 6.0, 6.0, 1.056263643405394, 0.6230305084149004, 0.2073330003168791], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 1, 1, 100.0, 5.0, 5, 5, 5.0, 5.0, 5.0, 5.0, 200.0, 117.96875, 39.2578125], "isController": false}, {"data": ["Keycloak 01 - GET OIDC Authorize (PKCE S256)", 1, 0, 0.0, 241.0, 241, 241, 241.0, 241.0, 241.0, 241.0, 4.149377593360996, 33.50298236514523, 1.551964470954357], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 1, 1, 100.0, 7.0, 7, 7, 7.0, 7.0, 7.0, 7.0, 142.85714285714286, 84.26339285714286, 52.176339285714285], "isController": false}, {"data": ["API 10 - POST /api/comparisons", 1, 1, 100.0, 7.0, 7, 7, 7.0, 7.0, 7.0, 7.0, 142.85714285714286, 84.26339285714286, 55.80357142857143], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 1, 1, 100.0, 22.0, 22, 22, 22.0, 22.0, 22.0, 22.0, 45.45454545454545, 18.821022727272727, 20.552201704545457], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 1, 1, 100.0, 78.0, 78, 78, 78.0, 78.0, 78.0, 78.0, 12.82051282051282, 7.349258814102564, 6.860977564102564], "isController": false}, {"data": ["Public 01 - GET / (Frontend)", 1, 0, 0.0, 38.0, 38, 38, 38.0, 38.0, 38.0, 38.0, 26.31578947368421, 19.479851973684212, 3.6749588815789473], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 1, 1, 100.0, 5.0, 5, 5, 5.0, 5.0, 5.0, 5.0, 200.0, 117.96875, 39.0625], "isController": false}, {"data": ["API 08 - GET /api/predictions/{dncnnId}", 15, 15, 100.0, 5.266666666666667, 4, 7, 5.0, 6.4, 7.0, 7.0, 1.056933483652762, 0.6234256094983089, 0.20746448263105974], "isController": false}, {"data": ["Public 02 - GET Keycloak OIDC Discovery", 1, 0, 0.0, 19.0, 19, 19, 19.0, 19.0, 19.0, 19.0, 52.63157894736842, 357.52467105263156, 10.176809210526317], "isController": false}, {"data": ["API 11 - GET /api/observations/{id}", 15, 15, 100.0, 4.666666666666666, 3, 6, 5.0, 6.0, 6.0, 6.0, 1.0584997530167244, 0.6243494636934585, 0.20880561534118977], "isController": false}, {"data": ["API 06 - POST /api/data/import (Reference PNG)", 1, 1, 100.0, 7.0, 7, 7, 7.0, 7.0, 7.0, 7.0, 142.85714285714286, 84.26339285714286, 492.7455357142857], "isController": false}, {"data": ["Security 03 - GET /api/models (Unauthenticated -> 401)", 1, 0, 0.0, 54.0, 54, 54, 54.0, 54.0, 54.0, 54.0, 18.51851851851852, 10.923032407407408, 2.7669270833333335], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 1, 1, 100.0, 6.0, 6, 6, 6.0, 6.0, 6.0, 6.0, 166.66666666666666, 98.30729166666667, 33.203125], "isController": false}]}, function(index, item){
        switch(index){
            // Errors pct
            case 3:
                item = item.toFixed(2) + '%';
                break;
            // Mean
            case 4:
            // Mean
            case 7:
            // Median
            case 8:
            // Percentile 1
            case 9:
            // Percentile 2
            case 10:
            // Percentile 3
            case 11:
            // Throughput
            case 12:
            // Kbytes/s
            case 13:
            // Sent Kbytes/s
                item = item.toFixed(2);
                break;
        }
        return item;
    }, [[0, 0]], 0, summaryTableHeader);

    // Create error table
    createTable($("#errorsTable"), {"supportsControllersDiscrimination": false, "titles": ["Type of error", "Number of errors", "% in errors", "% in all samples"], "items": [{"data": ["400/Bad Request", 2, 3.508771929824561, 3.278688524590164], "isController": false}, {"data": ["401", 55, 96.49122807017544, 90.1639344262295], "isController": false}]}, function(index, item){
        switch(index){
            case 2:
            case 3:
                item = item.toFixed(2) + '%';
                break;
        }
        return item;
    }, [[1, 1]]);

        // Create top5 errors by sampler
    createTable($("#top5ErrorsBySamplerTable"), {"supportsControllersDiscrimination": false, "overall": {"data": ["Total", 61, 57, "401", 55, "400/Bad Request", 2, "", "", "", "", "", ""], "isController": false}, "titles": ["Sample", "#Samples", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 07 - POST /api/predictions (U-Net)", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 01 - GET /api/models", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 09 - GET /api/predictions/{unetId}", 15, 15, "401", 15, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": [], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 10 - POST /api/comparisons", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 1, 1, "400/Bad Request", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 1, 1, "400/Bad Request", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": [], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 08 - GET /api/predictions/{dncnnId}", 15, 15, "401", 15, "", "", "", "", "", "", "", ""], "isController": false}, {"data": [], "isController": false}, {"data": ["API 11 - GET /api/observations/{id}", 15, 15, "401", 15, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 06 - POST /api/data/import (Reference PNG)", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}, {"data": [], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 1, 1, "401", 1, "", "", "", "", "", "", "", ""], "isController": false}]}, function(index, item){
        return item;
    }, [[0, 0]], 0);

});
